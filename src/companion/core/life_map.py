import json
import logging
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Any
from uuid import UUID

from companion.core.errors import InvalidError, NotFoundError
from companion.core.models import (
    ChatLine,
    ChatRole,
    ConversationMessage,
    LifeArea,
    LifeAreaDetails,
    LifeMapArea,
    LifeThread,
    MemoryItem,
    ModelStep,
    UserSnapshot,
)
from companion.core.platform_settings import (
    LIFE_MAP_MODEL,
    LIFE_MAP_PROMPT,
    LIFE_MAP_THINKING,
    thinking_to_use,
)
from companion.core.ports import Clock, Repositories
from companion.core.transcripts import to_transcript_lines
from companion.core.usage import UsageRecordingChatModel

logger = logging.getLogger(__name__)

LIFE_AREA_NAME_MAX_LENGTH = 60
LIFE_AREA_DESCRIPTION_MAX_LENGTH = 300

DEFAULT_LIFE_AREAS: Mapping[LifeArea, LifeAreaDetails] = {
    details.area: details
    for details in (
        LifeAreaDetails(
            LifeArea.WORK,
            "Work and career",
            "Their job or studies, the people there and where they want it to go.",
        ),
        LifeAreaDetails(
            LifeArea.FAMILY,
            "Family",
            "Parents, siblings, children and other relatives, and how they get on.",
        ),
        LifeAreaDetails(
            LifeArea.PARTNER,
            "Partner",
            "Their partner or love life: who, how it is going and what they want.",
        ),
        LifeAreaDetails(
            LifeArea.FRIENDS,
            "Friends",
            "Their friends and social life, and who they lean on.",
        ),
        LifeAreaDetails(
            LifeArea.HEALTH,
            "Health",
            "Body and mind: conditions, sleep, food, exercise and how they cope.",
        ),
        LifeAreaDetails(
            LifeArea.MONEY,
            "Money",
            "How they stand with money: income, worries, debts and savings.",
        ),
        LifeAreaDetails(
            LifeArea.HOME,
            "Home",
            "Where and with whom they live, pets included, and how home feels.",
        ),
        LifeAreaDetails(
            LifeArea.INTERESTS,
            "Interests",
            "What they do for fun and what they are into.",
        ),
        LifeAreaDetails(
            LifeArea.GOALS,
            "Goals and ambitions",
            "What they are working toward and want their life to become.",
        ),
        LifeAreaDetails(
            LifeArea.VALUES,
            "Values",
            "What matters most to them and what they believe about living well.",
        ),
    )
}

LIFE_AREA_CHECKLISTS: Mapping[LifeArea, tuple[str, ...]] = {
    LifeArea.WORK: (
        "What they do for work or study",
        "How they feel about it",
        "The people there and how they get on with them",
        "What they want from their career",
    ),
    LifeArea.FAMILY: (
        "Who is in their family",
        "How close they are to each of them",
        "Where their family lives and how often they are in touch",
        "Any strain or worry in the family",
    ),
    LifeArea.PARTNER: (
        "Whether they have a partner, or want one",
        "Who their partner is and how long they have been together",
        "How the relationship is going",
        "What they want for it",
    ),
    LifeArea.FRIENDS: (
        "Who their close friends are",
        "How often they see or talk to them",
        "Who they turn to when things are hard",
        "How they feel about their social life",
    ),
    LifeArea.HEALTH: (
        "How their physical health is, and any condition they live with",
        "How they sleep, eat and move",
        "How their mental health is",
        "What they do to look after themselves",
    ),
    LifeArea.MONEY: (
        "How they earn their living and whether money is tight or comfortable",
        "Any money worry or debt",
        "What they are saving up or paying for",
    ),
    LifeArea.HOME: (
        "Where they live",
        "Who they live with, pets included",
        "How they feel about their home",
        "Whether a move is planned or wanted",
    ),
    LifeArea.INTERESTS: (
        "What they do for fun",
        "What they are into right now (shows, music, games, books)",
        "What they would do more of if they had the time",
    ),
    LifeArea.GOALS: (
        "What they are working toward right now",
        "What they want their life to look like in a few years",
        "What gets in their way",
    ),
    LifeArea.VALUES: (
        "What matters most to them",
        "What they believe about living well (faith, principles)",
        "What they will not compromise on",
    ),
}


class LifeMapAreaNotFoundError(NotFoundError):
    """Raised when a User has no Life Map entry for a life area."""

    shown_message = "Life Map area not found"


class InvalidLifeAreaError(InvalidError):
    """Raised when a life area's new name or description can't be saved."""


def life_area_details(edited: Sequence[LifeAreaDetails]) -> list[LifeAreaDetails]:
    """Give every life area's wording, in the fixed order.

    Args:
        edited: The wording Admins saved, for the areas they edited.

    Returns:
        One per life area: the Admin's wording where there is one, else the
        wording fixed in code.
    """
    by_area = {details.area: details for details in edited}
    return [by_area.get(area, DEFAULT_LIFE_AREAS[area]) for area in LifeArea]


def list_life_areas(repositories: Repositories) -> list[LifeAreaDetails]:
    """Read every life area's wording, in the fixed order.

    Args:
        repositories: Where the wording Admins saved is stored.

    Returns:
        One per life area, with an Admin's wording where there is one.
    """
    return life_area_details(repositories.life_map.list_edited_areas())


def read_life_areas(value: Any) -> tuple[LifeArea, ...] | None:
    """Read the life area tags a model wrote for a Memory Item or Life Thread.

    Args:
        value: The tags, as the model wrote them: a list of area keys.

    Returns:
        The areas it named, each once, in the fixed order, leaving out
        anything that isn't a life area; None if it gave no list.
    """
    if not isinstance(value, list):
        return None
    named = {key.strip().lower() for key in value if isinstance(key, str)}
    return tuple(area for area in LifeArea if area.value in named)


def read_life_area(value: Any) -> LifeArea | None:
    """Read the one life area a model named by its key.

    Args:
        value: The key, e.g. "work".

    Returns:
        The life area; None if it names none.
    """
    areas = read_life_areas([value]) or ()
    return areas[0] if areas else None


def describe_life_areas_to_tag(areas: Sequence[LifeAreaDetails], what: str) -> str:
    """Write the life areas for a model that tags what it saves.

    Args:
        areas: Every life area's wording, in order.
        what: What is tagged, e.g. "Memory Item you add or update".

    Returns:
        The rule to tag each with one or more areas, and one line per area,
        e.g. "- work (Work and career): Their job or studies...".
    """
    lines = "\n".join(
        f"- {details.area.value} ({details.name}): {details.description}"
        for details in areas
    )
    return (
        f"Life areas. Give each {what} the parts of life it is about, as "
        f'"areas": a list of one or more of these keys, e.g. '
        f'["work", "family"]:\n{lines}'
    )


def touched_life_areas(
    items: Sequence[MemoryItem],
    threads: Sequence[LifeThread],
    forgotten: Sequence[LifeArea] = (),
) -> list[LifeArea]:
    """Give the life areas a Conversation touched, from the tags.

    Args:
        items: The Memory Items the Conversation added or changed.
        threads: The Life Threads it touched.
        forgotten: The life areas a Memory Item was removed from.

    Returns:
        Every area any of them is tagged with, and the forgotten ones, each
        once, in the fixed order.
    """
    tagged = (
        {area for item in items for area in item.life_areas}
        | {area for thread in threads for area in thread.life_areas}
        | set(forgotten)
    )
    return [area for area in LifeArea if area in tagged]


def read_life_map_answer(answer: str) -> list[Any] | None:
    """Read the areas the Life Map model wrote from its JSON answer.

    Text around the JSON object, such as a code fence, is ignored.

    Args:
        answer: The model's answer.

    Returns:
        The areas, as the model wrote them; None if it can't be read.
    """
    start, end = answer.find("{"), answer.rfind("}")
    if start == -1 or end < start:
        return None
    try:
        parsed = json.loads(answer[start : end + 1])
    except json.JSONDecodeError:
        return None
    if not isinstance(parsed, dict) or not isinstance(parsed.get("areas"), list):
        return None
    entries: list[Any] = parsed["areas"]
    return entries


def read_missing_points(value: Any, checklist: Sequence[str]) -> tuple[str, ...] | None:
    """Read the checklist points a model said are still missing.

    Args:
        value: The points, as the model wrote them: a list of numbers,
            counted from 1.
        checklist: The area's checklist.

    Returns:
        The points it named that are on the checklist, each once, in
        checklist order; None if it gave no list, so a broken answer is
        never read as "nothing is missing".
    """
    if not isinstance(value, list):
        return None
    numbers = {
        number
        for number in value
        if isinstance(number, int) and not isinstance(number, bool)
    }
    return tuple(
        point for number, point in enumerate(checklist, start=1) if number in numbers
    )


def plan_life_map(
    entries: Sequence[Any],
    touched: Sequence[LifeArea],
    user_id: UUID,
    now: datetime,
) -> list[LifeMapArea]:
    """Turn the areas the model wrote into Life Map entries that are safe to save.

    An entry is skipped when it names an area the Conversation didn't
    touch, has no summary of what is known, has no list of missing points,
    or repeats an area.

    Args:
        entries: The areas, as the model wrote them.
        touched: The life areas the Conversation touched.
        user_id: The User they are about.
        now: When they are written.

    Returns:
        One entry per touched area the model answered for.
    """
    planned: dict[LifeArea, LifeMapArea] = {}
    touched_by_key = {area.value: area for area in touched}
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        area = touched_by_key.get(str(entry.get("area")).strip().lower())
        known = entry.get("known")
        if area is None or area in planned:
            continue
        if not isinstance(known, str) or not known.strip():
            continue
        missing = read_missing_points(entry.get("missing"), LIFE_AREA_CHECKLISTS[area])
        if missing is None:
            continue
        planned[area] = LifeMapArea(
            user_id=user_id,
            area=area,
            known=known.strip(),
            missing=missing,
            updated_at=now,
        )
    return list(planned.values())


def whole_life_map(
    entries: Sequence[LifeMapArea], user_id: UUID, now: datetime
) -> list[LifeMapArea]:
    """Give a User's Life Map with every life area on it.

    Args:
        entries: The User's Life Map entries written so far.
        user_id: The User.
        now: The current time.

    Returns:
        One entry per life area, in the fixed order: the written one where
        there is one, else an entry with nothing known and the area's whole
        checklist missing, since Zeph knows nothing about it yet.
    """
    written = {entry.area: entry for entry in entries}
    return [
        written.get(
            area,
            LifeMapArea(
                user_id=user_id,
                area=area,
                known="",
                missing=LIFE_AREA_CHECKLISTS[area],
                updated_at=now,
            ),
        )
        for area in LifeArea
    ]


@dataclass(frozen=True)
class LifeMapContext:
    """What the Life Map model is shown about a User, beyond the Conversation.

    Attributes:
        areas: Every life area's wording, by area.
        life_map: The User's Life Map entries so far, by area.
        items: The User's Memory Items.
        threads: The User's Life Threads.
    """

    areas: Mapping[LifeArea, LifeAreaDetails]
    life_map: Mapping[LifeArea, LifeMapArea]
    items: Sequence[MemoryItem]
    threads: Sequence[LifeThread]


def describe_touched_area(area: LifeArea, context: LifeMapContext) -> str:
    """Write one touched life area for the Life Map model.

    Args:
        area: The life area.
        context: The wording, the Life Map so far and the User's memory.

    Returns:
        Its key, name and description, its numbered checklist, what was
        known so far, and the Memory Items and Life Threads tagged with it.
    """
    details = context.areas[area]
    checklist = "\n".join(
        f"{number}. {point}"
        for number, point in enumerate(LIFE_AREA_CHECKLISTS[area], start=1)
    )
    entry = context.life_map.get(area)
    item_lines = "\n".join(
        f"- {item.content}" for item in context.items if area in item.life_areas
    )
    thread_lines = "\n".join(
        f"- {thread.title}: {thread.story}"
        for thread in context.threads
        if area in thread.life_areas
    )
    return (
        f"[{area.value}] {details.name}: {details.description}\n"
        f"What a close friend would know:\n{checklist}\n"
        f"Known so far: {entry.known if entry else 'Nothing yet.'}\n"
        f"Memory Items in this area:\n{item_lines or 'None.'}\n"
        f"Life Threads in this area:\n{thread_lines or 'None.'}"
    )


def describe_life_map_to_write(
    touched: Sequence[LifeArea],
    context: LifeMapContext,
    messages: Sequence[ConversationMessage],
    time_zone: str | None,
) -> str:
    """Write what the Life Map model is given.

    Args:
        touched: The life areas the Conversation touched.
        context: The wording, the Life Map so far and the User's memory.
        messages: The Conversation's messages, oldest first.
        time_zone: The User's IANA time zone, for the days.

    Returns:
        The touched areas only, each as `describe_touched_area` writes it,
        and the Conversation.
    """
    area_blocks = "\n\n".join(describe_touched_area(area, context) for area in touched)
    return (
        f"Life areas this Conversation touched:\n\n{area_blocks}\n\n"
        f"The Conversation:\n{to_transcript_lines(list(messages), time_zone)}"
    )


class LifeMapKeeper:
    """Writes what Zeph knows and is missing in each life area a Conversation touched.

    One model call per Conversation end, and none when the Conversation
    touched no life area.
    """

    def __init__(
        self,
        repositories: Repositories,
        chat_model: UsageRecordingChatModel,
        clock: Clock,
    ) -> None:
        """Set up the keeper.

        Args:
            repositories: Where the Life Map, Memory Items and Life Threads
                are stored.
            chat_model: Writes Known and Missing and records the tokens used.
            clock: Tells the current time.
        """
        self._repositories = repositories
        self._chat_model = chat_model
        self._clock = clock

    def keep_from(
        self,
        snapshot: UserSnapshot,
        messages: Sequence[ConversationMessage],
        touched: Sequence[LifeArea],
        forgotten: Sequence[LifeArea] = (),
    ) -> list[LifeMapArea]:
        """Update the User's Life Map for the areas a Conversation touched.

        The entry of an area a Memory Item was removed from is deleted
        first, so what is known there is written again from what is left
        and never repeats the removed fact. An unreadable answer is asked
        again once; if it is still unreadable nothing more changes.

        Args:
            snapshot: The User whose Conversation it was.
            messages: Its messages, oldest first.
            touched: The life areas it touched, from the tags on the Memory
                Items and Life Threads it changed.
            forgotten: Those of them a Memory Item was removed from, or
                moved out of.

        Returns:
            The entries written; none when no area was touched.
        """
        if not touched:
            return []
        user_id = snapshot.user.id
        life_map = self._repositories.life_map
        life_map.delete_areas(user_id, forgotten)
        context = LifeMapContext(
            areas={
                details.area: details for details in list_life_areas(self._repositories)
            },
            life_map={entry.area: entry for entry in life_map.list_for_user(user_id)},
            items=self._repositories.user_memory.list_items(user_id),
            threads=self._repositories.life_threads.list_for_user(user_id),
        )
        entries = self._ask(
            snapshot,
            describe_life_map_to_write(
                touched, context, messages, snapshot.user.time_zone
            ),
        )
        if entries is None:
            logger.warning("The Life Map step gave no readable answer")
            return []
        planned = plan_life_map(entries, touched, user_id, self._clock.now())
        life_map.save_many(planned)
        return planned

    def _ask(self, snapshot: UserSnapshot, description: str) -> list[Any] | None:
        """Ask the model about the touched areas, once more if it can't be read.

        Args:
            snapshot: The User whose Conversation it was.
            description: The touched areas and the Conversation.

        Returns:
            The areas it wrote, or None if both answers were unreadable.
        """
        settings = snapshot.settings
        for _ in range(2):
            answer = self._chat_model.generate(
                snapshot=snapshot,
                step=ModelStep.LIFE_MAP,
                model=settings.get(LIFE_MAP_MODEL),
                thinking=thinking_to_use(settings, LIFE_MAP_MODEL, LIFE_MAP_THINKING),
                instructions=settings.get(LIFE_MAP_PROMPT),
                history=[ChatLine(role=ChatRole.USER, text=description)],
            )
            entries = read_life_map_answer(answer)
            if entries is not None:
                return entries
        return None


@dataclass(frozen=True)
class ShownLifeMapArea:
    """One life area as a User sees it on their Life Map.

    Attributes:
        details: The area's wording.
        entry: What Zeph knows about it; None if nothing yet.
    """

    details: LifeAreaDetails
    entry: LifeMapArea | None


class LifeMapService:
    """Lets a User see and delete their Life Map, and Admins word the life areas."""

    def __init__(self, repositories: Repositories) -> None:
        """Set up the service.

        Args:
            repositories: Where the Life Map and the life areas' wording
                are stored.
        """
        self._repositories = repositories

    def list_areas(self) -> list[LifeAreaDetails]:
        """List every life area's wording, in the fixed order.

        Returns:
            One per life area, with an Admin's wording where there is one.
        """
        return list_life_areas(self._repositories)

    def update_area(
        self, area: LifeArea, name: str, description: str
    ) -> LifeAreaDetails:
        """Save an Admin's name and description for a life area.

        Args:
            area: The life area.
            name: Its new name.
            description: Its new description.

        Returns:
            The saved wording, without surrounding spaces.

        Raises:
            InvalidLifeAreaError: If either is empty or too long.
        """
        name, description = name.strip(), description.strip()
        if not name or len(name) > LIFE_AREA_NAME_MAX_LENGTH:
            raise InvalidLifeAreaError(
                f"A name is needed, up to {LIFE_AREA_NAME_MAX_LENGTH} characters."
            )
        if not description or len(description) > LIFE_AREA_DESCRIPTION_MAX_LENGTH:
            raise InvalidLifeAreaError(
                "A description is needed, up to "
                f"{LIFE_AREA_DESCRIPTION_MAX_LENGTH} characters."
            )
        details = LifeAreaDetails(area=area, name=name, description=description)
        self._repositories.life_map.save_area_details(details)
        return details

    def list_for_user(self, user_id: UUID) -> list[ShownLifeMapArea]:
        """List a User's Life Map: every life area, with what Zeph knows.

        Args:
            user_id: The User's ID.

        Returns:
            One per life area, in the fixed order.
        """
        entries = {
            entry.area: entry
            for entry in self._repositories.life_map.list_for_user(user_id)
        }
        return [
            ShownLifeMapArea(details=details, entry=entries.get(details.area))
            for details in self.list_areas()
        ]

    def delete_area(self, user_id: UUID, area: LifeArea) -> None:
        """Delete what Zeph knows about one life area of a User.

        Args:
            user_id: The User's ID.
            area: The life area.

        Raises:
            LifeMapAreaNotFoundError: If the User's Life Map has nothing
                for that area.
        """
        if not self._repositories.life_map.delete_areas(user_id, [area]):
            raise LifeMapAreaNotFoundError
