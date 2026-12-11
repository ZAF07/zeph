import json
import logging
from collections.abc import Sequence
from dataclasses import dataclass, replace
from datetime import date, datetime
from typing import Any
from uuid import UUID, uuid4

from companion.core.curiosities import CuriosityKeeper
from companion.core.formulations import FormulationKeeper
from companion.core.journey_judging import JourneyJudge
from companion.core.journeys import StageJourneyMaker, count_due_conversations
from companion.core.leads import LeadOutcome
from companion.core.life_map import (
    LifeMapKeeper,
    describe_life_areas_to_tag,
    list_life_areas,
    read_life_areas,
    touched_life_areas,
)
from companion.core.life_threads import LifeThreadKeeper
from companion.core.memory_retrieval import format_time
from companion.core.model_call_log import start_trace
from companion.core.models import (
    ChannelPhoto,
    ChatLine,
    ChatRole,
    Conversation,
    ConversationMessage,
    DaySummary,
    Feature,
    LifeArea,
    LifeAreaDetails,
    LifeThread,
    MemoryCategory,
    MemoryChanges,
    MemoryItem,
    MemorySource,
    MessageDirection,
    ModelStep,
    Observation,
    PlatformSettings,
    SharedPhoto,
    TraceKind,
    Understanding,
    UserSnapshot,
)
from companion.core.move_outcomes import MoveOutcomeKeeper
from companion.core.observations import ObservationKeeper
from companion.core.patterns import PatternKeeper
from companion.core.personal_stickers import PersonalStickerKeeper
from companion.core.platform_settings import (
    MEMORY_PROCESSING_MODEL,
    MEMORY_PROCESSING_PROMPT,
    MEMORY_PROCESSING_THINKING,
    thinking_to_use,
)
from companion.core.ports import Clock, Embedder, Repositories
from companion.core.step_check import StepCheck
from companion.core.timing import day_span, users_today
from companion.core.transcripts import to_transcript_lines
from companion.core.usage import UsageRecordingChatModel
from companion.core.user_portrait import PortraitWriter
from companion.core.user_snapshot import UserSnapshotLoader

logger = logging.getLogger(__name__)

NO_CHANGES = MemoryChanges(added=[], updated=[], removed_ids=[])
MEMORY_ITEMS_TO_TAG = "Memory Item you add or update"


@dataclass(frozen=True)
class ProcessingAnswer:
    """What the post-conversation processing model said about a Conversation.

    Attributes:
        summary: The day's Day Summary: what happened and how it felt.
        mood: How the User seemed through the day, as an arc when it moved.
        offered: What the Companion offered and how it landed; "" if
            nothing.
        operations: The add, update and remove operations, as the model
            wrote them; each is checked before it is used.
        photos_to_keep: The photos it picked to keep as Shared Photos, as
            the model wrote them; each is checked before it is used.
    """

    summary: str
    mood: str
    offered: str
    operations: list[Any]
    photos_to_keep: list[Any]


@dataclass(frozen=True)
class SentPhoto:
    """A photo the User sent in a Conversation, and when.

    Attributes:
        photo: The photo, with its description and caption.
        sent_at: When the message it came in was sent.
    """

    photo: ChannelPhoto
    sent_at: datetime


@dataclass(frozen=True)
class EarlierConversation:
    """A Conversation that started earlier on the same day, for its Day Summary.

    Attributes:
        started_at: When it started.
        messages: Its messages, oldest first.
    """

    started_at: datetime
    messages: list[ConversationMessage]


@dataclass(frozen=True)
class MemoryChangeContext:
    """What a Conversation's Memory Item operations are checked against.

    Attributes:
        user_id: The User the Memory Items are about.
        conversation_id: The Conversation they were learned in.
        now: When the changes are being made.
        items_by_number: The User's current Memory Items, by the number the
            model was shown for each.
        active_categories: The Memory Categories new items may go in, by
            name in lower case.
    """

    user_id: UUID
    conversation_id: UUID
    now: datetime
    items_by_number: dict[int, MemoryItem]
    active_categories: dict[str, MemoryCategory]


def read_processing_answer(answer: str) -> ProcessingAnswer | None:
    """Read the post-conversation processing model's JSON answer.

    Text around the JSON object, such as a code fence, is ignored.

    Args:
        answer: The model's answer.

    Returns:
        The answer, or None if it has no JSON object with a summary and mood.
    """
    start, end = answer.find("{"), answer.rfind("}")
    if start == -1 or end < start:
        return None
    try:
        parsed = json.loads(answer[start : end + 1])
    except json.JSONDecodeError:
        return None
    if not isinstance(parsed, dict):
        return None
    summary, mood = parsed.get("summary"), parsed.get("mood")
    offered = parsed.get("offered")
    operations = parsed.get("memory_operations", [])
    photos_to_keep = parsed.get("photos_to_keep", [])
    if not isinstance(summary, str) or not summary.strip():
        return None
    if not isinstance(mood, str) or not mood.strip():
        return None
    if not isinstance(operations, list):
        operations = []
    if not isinstance(photos_to_keep, list):
        photos_to_keep = []
    return ProcessingAnswer(
        summary=summary.strip(),
        mood=mood.strip(),
        offered=offered.strip() if isinstance(offered, str) else "",
        operations=operations,
        photos_to_keep=photos_to_keep,
    )


def read_text_field(operation: dict[str, Any], key: str) -> str | None:
    """Read a non-empty text field from an operation.

    Args:
        operation: One operation from the model.
        key: The field's name.

    Returns:
        The text without surrounding spaces, or None if it is missing or empty.
    """
    value = operation.get(key)
    if not isinstance(value, str) or not value.strip():
        return None
    return value.strip()


def plan_memory_changes(
    operations: list[Any], context: MemoryChangeContext
) -> MemoryChanges:
    """Turn the model's operations into changes that are safe to save.

    An operation is skipped when it names an unknown item, an archived or
    unknown category, has no content, repeats a fact already remembered, or
    touches an item another operation already changed. Each added or
    updated item takes the life areas the operation names; an update that
    names none keeps the item's areas. The areas of a removed item, and
    those an update moves an item out of, are given as forgotten.

    Args:
        operations: The operations, as the model wrote them.
        context: The User's current Memory Items and the active categories.

    Returns:
        The Memory Items to add, update and remove.
    """
    added: list[MemoryItem] = []
    updated: list[MemoryItem] = []
    removed_ids: list[UUID] = []
    forgotten_life_areas: set[LifeArea] = set()
    touched_numbers: set[int] = set()
    known_contents = {item.content.lower() for item in context.items_by_number.values()}
    for operation in operations:
        if not isinstance(operation, dict):
            continue
        action = operation.get("action")
        content = read_text_field(operation, "content")
        category_name = (read_text_field(operation, "category") or "").lower()
        category = context.active_categories.get(category_name)
        if action == "add":
            if content is None or category is None:
                continue
            if content.lower() in known_contents:
                continue
            known_contents.add(content.lower())
            added.append(
                MemoryItem(
                    id=uuid4(),
                    user_id=context.user_id,
                    category_id=category.id,
                    content=content,
                    source=MemorySource.CONVERSATION,
                    source_conversation_id=context.conversation_id,
                    created_at=context.now,
                    updated_at=context.now,
                    life_areas=read_life_areas(operation.get("areas")) or (),
                )
            )
            continue
        number = operation.get("item")
        if not isinstance(number, int) or number in touched_numbers:
            continue
        existing = context.items_by_number.get(number)
        if existing is None:
            continue
        if action == "update" and content is not None:
            touched_numbers.add(number)
            life_areas = read_life_areas(operation.get("areas")) or existing.life_areas
            forgotten_life_areas.update(set(existing.life_areas) - set(life_areas))
            updated.append(
                MemoryItem(
                    id=existing.id,
                    user_id=existing.user_id,
                    category_id=category.id if category else existing.category_id,
                    content=content,
                    source=MemorySource.CONVERSATION,
                    source_conversation_id=context.conversation_id,
                    created_at=existing.created_at,
                    updated_at=context.now,
                    life_areas=life_areas,
                )
            )
        elif action == "remove":
            touched_numbers.add(number)
            removed_ids.append(existing.id)
            forgotten_life_areas.update(existing.life_areas)
    return MemoryChanges(
        added=added,
        updated=updated,
        removed_ids=removed_ids,
        forgotten_life_areas=tuple(
            area for area in LifeArea if area in forgotten_life_areas
        ),
    )


def list_sent_photos(messages: list[ConversationMessage]) -> list[SentPhoto]:
    """List the photos the User sent in a Conversation that were viewed.

    Args:
        messages: The Conversation's messages, oldest first.

    Returns:
        The viewed photos, in the order sent.
    """
    return [
        SentPhoto(photo=photo, sent_at=message.sent_at)
        for message in messages
        if message.direction == MessageDirection.INCOMING
        for photo in message.photos
        if photo.viewed and photo.description
    ]


def plan_new_shared_photos(
    photos_to_keep: list[Any],
    photos_by_number: dict[int, SentPhoto],
    user_id: UUID,
    conversation_id: UUID,
) -> list[SharedPhoto]:
    """Turn the photos the model picked into Shared Photos that are safe to save.

    A pick is skipped when it names an unknown photo, has no note, or
    names a photo already picked.

    Args:
        photos_to_keep: The picks, as the model wrote them.
        photos_by_number: The photos it was shown, by number.
        user_id: The User who sent them.
        conversation_id: The Conversation they came in.

    Returns:
        The Shared Photos to save.
    """
    kept: list[SharedPhoto] = []
    picked_numbers: set[int] = set()
    for pick in photos_to_keep:
        if not isinstance(pick, dict):
            continue
        number = pick.get("photo")
        note = read_text_field(pick, "note")
        if (
            not isinstance(number, int)
            or isinstance(number, bool)
            or note is None
            or number in picked_numbers
        ):
            continue
        sent = photos_by_number.get(number)
        if sent is None:
            continue
        picked_numbers.add(number)
        kept.append(
            SharedPhoto(
                id=uuid4(),
                user_id=user_id,
                file_id=sent.photo.file_id,
                file_unique_id=sent.photo.file_unique_id,
                description=sent.photo.description,
                note=note,
                caption=sent.photo.caption,
                sent_at=sent.sent_at,
                conversation_id=conversation_id,
            )
        )
    return kept


def describe_moods(understandings: list[Understanding], time_zone: str | None) -> str:
    """Write how the Companion read the User's mood at each Message.

    Args:
        understandings: The Conversation's Understandings, oldest first.
        time_zone: The User's IANA time zone, for the times.

    Returns:
        One line per Understanding, e.g. "- 17:02: anxious (high)"; "" if
        there are none.
    """
    return "\n".join(
        f"- {format_time(understanding.made_at, time_zone)}: "
        f"{understanding.form.mood or 'unclear'} "
        f"({understanding.form.intensity.value})"
        for understanding in understandings
    )


def describe_earlier_conversations(
    earlier: list[EarlierConversation], time_zone: str | None
) -> str:
    """Write the day's earlier Conversations, each under the time it started.

    Args:
        earlier: The day's earlier Conversations, oldest first.
        time_zone: The User's IANA time zone, for the times.

    Returns:
        One block per Conversation, its start time ("From 09:10:") above
        its transcript; "None." if there are none.
    """
    return (
        "\n\n".join(
            f"From {format_time(conversation.started_at, time_zone)}:\n"
            f"{to_transcript_lines(conversation.messages, time_zone)}"
            for conversation in earlier
        )
        or "None."
    )


def describe_conversation(
    messages: list[ConversationMessage],
    categories: list[MemoryCategory],
    items_by_number: dict[int, MemoryItem],
    photos_by_number: dict[int, SentPhoto],
    moods: str,
    earlier_today: str,
    time_zone: str | None,
    life_areas: Sequence[LifeAreaDetails],
) -> str:
    """Write what the post-conversation processing model is given.

    Args:
        messages: The Conversation's messages, oldest first.
        categories: Every Memory Category, archived ones included.
        items_by_number: The User's current Memory Items, by number.
        photos_by_number: The photos the User sent that were viewed, by
            number.
        moods: How the Companion read their mood at each Message that day,
            from `describe_moods`.
        earlier_today: The day's earlier Conversations, from
            `describe_earlier_conversations`.
        time_zone: The User's IANA time zone, for when a Replied-to Text was
            sent.
        life_areas: Every life area's wording, to tag Memory Items with.

    Returns:
        The Memory Categories new items may go in, the life areas to tag
        them with, what is already remembered, the photos the User sent,
        how they seemed through the day, the day's earlier Conversations
        and the one that just ended.
    """
    category_names = {category.id: category.name for category in categories}
    category_lines = "\n".join(
        f"- {category.name}: {category.description}"
        for category in categories
        if not category.archived
    )
    item_lines = "\n".join(
        f"[{number}] ({category_names.get(item.category_id, 'Other')}) {item.content}"
        for number, item in items_by_number.items()
    )
    photo_lines = "\n".join(
        f"[{number}] {sent.photo.description}"
        for number, sent in photos_by_number.items()
    )
    return (
        f"Memory Categories:\n{category_lines}\n\n"
        f"{describe_life_areas_to_tag(life_areas, MEMORY_ITEMS_TO_TAG)}\n\n"
        f"What is remembered now:\n{item_lines or 'Nothing yet.'}\n\n"
        f"Photos the person sent:\n{photo_lines or 'None.'}\n\n"
        f"How Zeph read their mood at each message today:\n"
        f"{moods or 'Not read.'}\n\n"
        f"Earlier today, for the Day Summary only:\n{earlier_today}\n\n"
        f"The Conversation that just ended:\n{to_transcript_lines(messages, time_zone)}"
    )


class DayMemoryWriter:
    """Rewrites the Day Summary of an ended Conversation's day and its User Memory.

    This is the first Conversation-end step: one model call, given all of
    the day's messages, rewrites the Day Summary and gives the Memory Item
    changes and the photos to keep as Shared Photos, all learned from the
    Conversation that ended.
    """

    def __init__(
        self,
        repositories: Repositories,
        chat_model: UsageRecordingChatModel,
        embedder: Embedder,
        clock: Clock,
    ) -> None:
        """Set up the writer.

        Args:
            repositories: Where Conversations, User Memory and settings are
                stored.
            chat_model: Writes the summary and the Memory Item operations,
                and records the tokens used.
            embedder: Embeds each Summary, so it can be found by meaning.
            clock: Tells the current time.
        """
        self._repositories = repositories
        self._chat_model = chat_model
        self._embedder = embedder
        self._clock = clock

    def write(
        self,
        snapshot: UserSnapshot,
        conversation: Conversation,
        messages: list[ConversationMessage],
    ) -> MemoryChanges:
        """Write the Day Summary, Memory Item changes and Shared Photos; mark processed.

        No photo is kept when Photo Viewing doesn't work for the User. An
        unreadable answer is asked again once, and if it is still unreadable
        nothing is saved, but the Conversation is still marked processed.

        Args:
            snapshot: The User whose Conversation it was.
            conversation: The ended Conversation.
            messages: Its messages, oldest first.

        Returns:
            The changes saved to the User's Memory Items and Shared Photos;
            none when the answer was unreadable.
        """
        user_memory = self._repositories.user_memory
        categories = self._repositories.memory_categories.list_all()
        user_id = snapshot.user.id
        items_by_number = dict(enumerate(user_memory.list_items(user_id), start=1))
        photos_by_number = (
            dict(enumerate(list_sent_photos(messages), start=1))
            if snapshot.works(Feature.PHOTO_VIEWING)
            else {}
        )
        day = users_today(snapshot.user.time_zone, conversation.started_at)
        moods, earlier_today = self._describe_day_so_far(snapshot, conversation, day)
        answer = self._ask(
            snapshot,
            describe_conversation(
                messages,
                categories,
                items_by_number,
                photos_by_number,
                moods,
                earlier_today,
                snapshot.user.time_zone,
                list_life_areas(self._repositories),
            ),
        )
        if answer is None:
            logger.warning("Post-conversation processing gave no readable answer")
            user_memory.save_processed_conversation(
                conversation.id, self._clock.now(), None, NO_CHANGES
            )
            return NO_CHANGES
        return self._save_memory(
            snapshot,
            conversation,
            day,
            answer,
            categories,
            items_by_number,
            photos_by_number,
        )

    def _describe_day_so_far(
        self, snapshot: UserSnapshot, conversation: Conversation, day: date
    ) -> tuple[str, str]:
        """Describe the day up to the ended Conversation, for its Day Summary.

        Only Conversations that started that day before it count, so one
        that started later and may still be open is never passed in as
        already learned from.

        Args:
            snapshot: The User whose Conversation it was.
            conversation: The ended Conversation.
            day: The day it started, in the User's time zone.

        Returns:
            How the Companion read their mood at each Message so far that
            day, and the day's earlier Conversations, written for the model.
        """
        time_zone = snapshot.user.time_zone
        conversations = self._repositories.conversations
        conversations_that_day = [
            conversation_that_day
            for conversation_that_day in conversations.list_started_between(
                snapshot.user.id, *day_span(day, time_zone)
            )
            if conversation_that_day.started_at <= conversation.started_at
        ]
        moods = describe_moods(
            [
                understanding
                for conversation_that_day in conversations_that_day
                for understanding in (
                    self._repositories.understandings.list_for_conversation(
                        conversation_that_day.id
                    )
                )
            ],
            time_zone,
        )
        earlier = [
            EarlierConversation(
                started_at=conversation_that_day.started_at,
                messages=conversations.list_messages(conversation_that_day.id),
            )
            for conversation_that_day in conversations_that_day
            if conversation_that_day.id != conversation.id
        ]
        return moods, describe_earlier_conversations(earlier, time_zone)

    def _save_memory(
        self,
        snapshot: UserSnapshot,
        conversation: Conversation,
        day: date,
        answer: ProcessingAnswer,
        categories: list[MemoryCategory],
        items_by_number: dict[int, MemoryItem],
        photos_by_number: dict[int, SentPhoto],
    ) -> MemoryChanges:
        """Save the Day Summary, Memory Item changes and Shared Photos; mark processed.

        Args:
            snapshot: The User whose Conversation it was.
            conversation: The ended Conversation.
            day: The day it started, in the User's time zone.
            answer: What the model said about it.
            categories: Every Memory Category, archived ones included.
            items_by_number: The User's Memory Items, by the number shown.
            photos_by_number: The photos it was shown, by number.

        Returns:
            The changes saved.
        """
        user_id = snapshot.user.id
        now = self._clock.now()
        changes = plan_memory_changes(
            answer.operations,
            MemoryChangeContext(
                user_id=user_id,
                conversation_id=conversation.id,
                now=now,
                items_by_number=items_by_number,
                active_categories={
                    category.name.lower(): category
                    for category in categories
                    if not category.archived
                },
            ),
        )
        changes = replace(
            changes,
            new_shared_photos=plan_new_shared_photos(
                answer.photos_to_keep, photos_by_number, user_id, conversation.id
            ),
        )
        summary = DaySummary(
            id=uuid4(),
            user_id=user_id,
            day=day,
            summary=answer.summary,
            mood=answer.mood,
            written_at=now,
            offered=answer.offered,
        )
        self._repositories.user_memory.save_processed_conversation(
            conversation.id, now, summary, changes, self._embed(summary)
        )
        return changes

    def _embed(self, summary: DaySummary) -> list[float] | None:
        """Embed a Day Summary, logging a failure instead of raising.

        Args:
            summary: The Day Summary.

        Returns:
            Its embedding; None if embedding failed, so the Summary is still
            saved but only found as one of the newest.
        """
        try:
            [embedding] = self._embedder.embed_passages([summary.summary])
        except Exception:
            logger.exception("Could not embed the Day Summary")
            return None
        return embedding

    def _ask(self, snapshot: UserSnapshot, description: str) -> ProcessingAnswer | None:
        """Ask the model about the Conversation, once more if it can't be read.

        Args:
            snapshot: The User whose Conversation it was.
            description: The categories, current memory and Conversation.

        Returns:
            The answer, or None if both answers were unreadable.
        """
        settings = snapshot.settings
        for _ in range(2):
            answer = self._chat_model.generate(
                snapshot=snapshot,
                step=ModelStep.CONVERSATION_END,
                model=settings.get(MEMORY_PROCESSING_MODEL),
                thinking=thinking_to_use(
                    settings, MEMORY_PROCESSING_MODEL, MEMORY_PROCESSING_THINKING
                ),
                instructions=settings.get(MEMORY_PROCESSING_PROMPT),
                history=[ChatLine(role=ChatRole.USER, text=description)],
            )
            processing_answer = read_processing_answer(answer)
            if processing_answer is not None:
                return processing_answer
        return None


class PostConversationProcessor:
    """Rewrites the Day Summary when a Conversation ends and updates User Memory.

    The Day Summary of the day the Conversation started is rewritten from
    all of that day's messages; everything else is learned from the
    Conversation that ended only, so nothing is learned twice. It changes
    their Memory Items, keeps the photos that matter to them as Shared
    Photos, updates their Life Threads, writes their Life Map for the
    life areas the Conversation touched, writes their Observations, links
    them to their Patterns and writes Formulations on why each Pattern
    happens, keeps their Curiosities and Move Outcomes and then rewrites
    their User Portrait. Each Day Summary records
    how their mood moved and what the Companion offered and how it landed,
    and is embedded, so it can be found by meaning however old it is.
    Separately from User Memory, it keeps the User's Personal Stickers.
    """

    def __init__(
        self,
        repositories: Repositories,
        user_snapshots: UserSnapshotLoader,
        chat_model: UsageRecordingChatModel,
        personal_sticker_keeper: PersonalStickerKeeper,
        life_thread_keeper: LifeThreadKeeper,
        life_map_keeper: LifeMapKeeper,
        observation_keeper: ObservationKeeper,
        pattern_keeper: PatternKeeper,
        formulation_keeper: FormulationKeeper,
        curiosity_keeper: CuriosityKeeper,
        journey_judge: JourneyJudge,
        journey_maker: StageJourneyMaker,
        step_check: StepCheck,
        move_outcome_keeper: MoveOutcomeKeeper,
        portrait_writer: PortraitWriter,
        embedder: Embedder,
        clock: Clock,
    ) -> None:
        """Set up the processor.

        Args:
            repositories: Where Conversations, User Memory and settings are
                stored.
            user_snapshots: Reads the User and their Features once per
                Conversation.
            chat_model: Writes the summary and the Memory Item operations,
                and records the tokens used.
            personal_sticker_keeper: Keeps the stickers the User sent whose
                meaning was clear.
            life_thread_keeper: Starts and adds to the User's Life Threads.
            life_map_keeper: Writes what Zeph knows and is missing in each
                life area the Conversation touched.
            observation_keeper: Writes the meaningful things the User said
                about themselves, in their exact words.
            pattern_keeper: Links new Observations to the User's Patterns
                and sets each Pattern's status.
            formulation_keeper: Writes and updates the User's Formulations
                and sets each one's status.
            curiosity_keeper: Writes, updates and closes the User's
                Curiosities.
            journey_judge: Judges how the User answered the Journeys raised
                in the Conversation and applies it.
            journey_maker: Makes the Reflect and Act Journeys due for the
                User.
            step_check: Checks the Recognition points once more, as the
                final sweep.
            move_outcome_keeper: Keeps what was learned about each Move made.
            portrait_writer: Rewrites the User's Portrait.
            embedder: Embeds each Summary, so it can be found by meaning.
            clock: Tells the current time.
        """
        self._repositories = repositories
        self._user_snapshots = user_snapshots
        self._personal_sticker_keeper = personal_sticker_keeper
        self._life_thread_keeper = life_thread_keeper
        self._life_map_keeper = life_map_keeper
        self._observation_keeper = observation_keeper
        self._pattern_keeper = pattern_keeper
        self._formulation_keeper = formulation_keeper
        self._curiosity_keeper = curiosity_keeper
        self._journey_judge = journey_judge
        self._journey_maker = journey_maker
        self._step_check = step_check
        self._move_outcome_keeper = move_outcome_keeper
        self._portrait_writer = portrait_writer
        self._clock = clock
        self._day_memory_writer = DayMemoryWriter(
            repositories, chat_model, embedder, clock
        )

    def process(self, conversation: Conversation, settings: PlatformSettings) -> None:
        """Process one ended Conversation and mark it processed.

        Personal Stickers are kept first; if that fails, the failure is
        logged and processing goes on. No photo is kept when Photo Viewing
        doesn't work for the User. One model call, given all of the
        day's messages, gives the day's rewritten Day Summary, the operations
        and the photos to keep as Shared Photos; an unreadable answer is asked
        again once, and if it is still unreadable nothing is saved, so a bad
        answer is never retried forever. Once the Conversation is marked
        processed, its Life Threads are kept, then the Life Map is written
        for the life areas its Memory Items and Life Threads are tagged
        with (no model call when there are none), starting again from
        nothing for an area a Memory Item was removed from, then its
        Observations are
        written and linked to the User's Patterns and their Formulations are
        written and updated (with no new Observations neither the Pattern
        model nor the Formulation model is called), then its Curiosities are
        kept while the Curiosities Feature works, then its Move Outcomes, and
        then the User Portrait is rewritten; if any of them fails, the
        failure is logged and not tried again, so nothing is ever added
        twice.

        Args:
            conversation: The ended Conversation.
            settings: The platform settings, read once for the tick.

        Raises:
            Exception: Whatever the chat model raises; the Conversation stays
                unprocessed so the next tick tries again.
        """
        snapshot = self._user_snapshots.find(
            conversation.user_id, settings, start_trace(TraceKind.CONVERSATION_END)
        )
        messages = self._repositories.conversations.list_messages(conversation.id)
        if snapshot is not None:
            self._keep_personal_stickers(snapshot, messages)
        if snapshot is None or not messages:
            self._repositories.user_memory.save_processed_conversation(
                conversation.id, self._clock.now(), None, NO_CHANGES
            )
            return
        memory_changes = self._day_memory_writer.write(snapshot, conversation, messages)
        threads = self._keep_life_threads(snapshot, conversation.id, messages)
        self._keep_life_map(
            snapshot,
            messages,
            touched_life_areas(
                [*memory_changes.added, *memory_changes.updated],
                threads,
                memory_changes.forgotten_life_areas,
            ),
            memory_changes.forgotten_life_areas,
        )
        new_observations = self._keep_observations(snapshot, messages)
        lead_outcomes = self._keep_patterns(snapshot, new_observations, conversation.id)
        if new_observations:
            self._keep_formulations(snapshot)
        if snapshot.works(Feature.CURIOSITIES):
            self._keep_curiosities(snapshot, conversation.id, messages, lead_outcomes)
        self._keep_journeys(snapshot, conversation.id, messages)
        self._keep_move_outcomes(snapshot, conversation.id, messages)
        self._write_portrait(snapshot)

    def learn_observations_and_patterns(
        self, snapshot: UserSnapshot, messages: list[ConversationMessage]
    ) -> list[Observation]:
        """Write one Conversation's Observations and link them to Patterns.

        With no new Observations the Pattern model isn't called. A failing
        step is logged, not raised. Used by the Intelligence backfill, which
        shows the Pattern model no Leads.

        Args:
            snapshot: The User whose Conversation it was.
            messages: Its messages, oldest first.

        Returns:
            The new Observations; none if writing them failed.
        """
        new_observations = self._keep_observations(snapshot, messages)
        self._keep_patterns(snapshot, new_observations, None)
        return new_observations

    def _keep_life_threads(
        self,
        snapshot: UserSnapshot,
        conversation_id: UUID,
        messages: list[ConversationMessage],
    ) -> list[LifeThread]:
        """Keep the User's Life Threads, logging a failure instead of raising.

        Args:
            snapshot: The User whose Conversation it was.
            conversation_id: The ended Conversation.
            messages: Its messages, oldest first.

        Returns:
            The Threads the Conversation touched; none if keeping failed.
        """
        try:
            return self._life_thread_keeper.keep_from(
                snapshot, conversation_id, messages
            )
        except Exception:
            logger.exception("Could not keep Life Threads")
            return []

    def _keep_life_map(
        self,
        snapshot: UserSnapshot,
        messages: list[ConversationMessage],
        touched: Sequence[LifeArea],
        forgotten: Sequence[LifeArea],
    ) -> None:
        """Write the User's Life Map, logging a failure instead of raising.

        Args:
            snapshot: The User whose Conversation it was.
            messages: Its messages, oldest first.
            touched: The life areas the Conversation touched.
            forgotten: Those of them a Memory Item was removed from.
        """
        try:
            self._life_map_keeper.keep_from(snapshot, messages, touched, forgotten)
        except Exception:
            logger.exception("Could not write the Life Map")

    def _keep_observations(
        self, snapshot: UserSnapshot, messages: list[ConversationMessage]
    ) -> list[Observation]:
        """Write the User's Observations, logging a failure instead of raising.

        Args:
            snapshot: The User whose Conversation it was.
            messages: Its messages, oldest first.

        Returns:
            The Observations the Conversation gave; none if writing failed.
        """
        try:
            return self._observation_keeper.keep_from(snapshot, messages)
        except Exception:
            logger.exception("Could not write Observations")
            return []

    def _keep_patterns(
        self,
        snapshot: UserSnapshot,
        new_observations: list[Observation],
        conversation_id: UUID | None,
    ) -> list[LeadOutcome]:
        """Keep the User's Patterns, logging a failure instead of raising.

        Args:
            snapshot: The User whose Conversation it was.
            new_observations: The Observations the Conversation gave.
            conversation_id: The ended Conversation, whose open Leads the
                Pattern model is shown; None for a backfill.

        Returns:
            What the step found for each open Lead; none if keeping failed.
        """
        try:
            return self._pattern_keeper.keep_from(
                snapshot, new_observations, conversation_id
            )
        except Exception:
            logger.exception("Could not keep Patterns")
            return []

    def _keep_formulations(self, snapshot: UserSnapshot) -> None:
        """Keep the User's Formulations, logging a failure instead of raising.

        Args:
            snapshot: The User whose Conversation it was.
        """
        try:
            self._formulation_keeper.keep_for(snapshot)
        except Exception:
            logger.exception("Could not keep Formulations")

    def _write_portrait(self, snapshot: UserSnapshot) -> None:
        """Rewrite the User's Portrait, logging a failure instead of raising.

        Args:
            snapshot: The User whose Conversation it was.
        """
        try:
            self._portrait_writer.write(snapshot)
        except Exception:
            logger.exception("Could not write the User Portrait")

    def _keep_curiosities(
        self,
        snapshot: UserSnapshot,
        conversation_id: UUID,
        messages: list[ConversationMessage],
        lead_outcomes: Sequence[LeadOutcome],
    ) -> None:
        """Keep the User's Curiosities, logging a failure instead of raising.

        Args:
            snapshot: The User whose Conversation it was.
            conversation_id: The ended Conversation.
            messages: Its messages, oldest first.
            lead_outcomes: What the Pattern step found for each open Lead.
        """
        try:
            self._curiosity_keeper.keep_from(
                snapshot, conversation_id, messages, lead_outcomes
            )
        except Exception:
            logger.exception("Could not keep Curiosities")

    def _keep_journeys(
        self,
        snapshot: UserSnapshot,
        conversation_id: UUID,
        messages: list[ConversationMessage],
    ) -> None:
        """Judge and count the Journeys, sweep Recognise, make those due.

        The final sweep checks the Recognition points once more and reaches
        Recognise for a Formulation now Supported and relevant, but not
        again for a Journey judging just recognised at Validate. Then each
        Journey's due count is kept, after judging, so a Journey that rests
        now goes back to 0. A failure in any of them is logged, not raised.

        Args:
            snapshot: The User whose Conversation it was.
            conversation_id: The ended Conversation.
            messages: Its messages, oldest first.
        """
        checked_at_the_end: frozenset[UUID] = frozenset()
        try:
            checked_at_the_end = self._journey_judge.judge(
                snapshot, conversation_id, messages
            )
        except Exception:
            logger.exception("Could not judge Journeys")
        try:
            self._step_check.final_sweep(snapshot, conversation_id, checked_at_the_end)
        except Exception:
            logger.exception("Could not sweep Recognise")
        try:
            count_due_conversations(
                self._repositories, snapshot.user.id, conversation_id
            )
        except Exception:
            logger.exception("Could not count the Conversations Journeys were due in")
        try:
            self._journey_maker.make(snapshot)
        except Exception:
            logger.exception("Could not make the Journeys due")

    def _keep_move_outcomes(
        self,
        snapshot: UserSnapshot,
        conversation_id: UUID,
        messages: list[ConversationMessage],
    ) -> None:
        """Keep the User's Move Outcomes, logging a failure instead of raising.

        Args:
            snapshot: The User whose Conversation it was.
            conversation_id: The ended Conversation.
            messages: Its messages, oldest first.
        """
        try:
            self._move_outcome_keeper.keep_from(snapshot, conversation_id, messages)
        except Exception:
            logger.exception("Could not keep Move Outcomes")

    def _keep_personal_stickers(
        self, snapshot: UserSnapshot, messages: list[ConversationMessage]
    ) -> None:
        """Keep the User's Personal Stickers, logging a failure instead of raising.

        Args:
            snapshot: The User whose Conversation it was.
            messages: The Conversation's messages, oldest first.
        """
        try:
            self._personal_sticker_keeper.keep_from(snapshot, messages)
        except Exception:
            logger.exception("Could not keep Personal Stickers")
