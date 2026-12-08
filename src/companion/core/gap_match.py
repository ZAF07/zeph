"""The Gap Match: casual chat fills Journey gaps (ADR-0044, GRILL Q4).

After each reply, the User's latest texts are compared by meaning with the
gaps of their Journeys the reply wasn't working on. Only when one passes the
Admin-set closeness bar is the Gap Match model asked whether the texts fill
it. A filled gap is kept as a Gap note, with the quote and its context; it
never moves a step or a status. The next Understanding and Director are
shown the notes kept since the User's last message. The rules are in
`gap_rules`.
"""

import logging
from collections.abc import Sequence
from uuid import UUID, uuid4

from companion.core.gap_notes import describe_gap_notes_for
from companion.core.gap_rules import (
    FilledGap,
    describe_gaps_to_match,
    gaps_passing_bar,
    is_new_note,
    journey_plain_names,
    latest_user_texts,
    notes_since_last_message,
    open_gaps,
    read_gap_match_answer,
    sentences_to_compare,
)
from companion.core.journey_evidence import WITH_CONTEXT, evidence_context_for
from companion.core.journeys import closeness, formulations_by_id
from companion.core.models import (
    ChatLine,
    ChatRole,
    ConversationMessage,
    DirectionRecord,
    GapNote,
    JourneyGap,
    ModelStep,
    UserSnapshot,
)
from companion.core.platform_settings import (
    GAP_MATCH_CLOSENESS_PERCENT,
    GAP_MATCH_MODEL,
    GAP_MATCH_PROMPT,
    GAP_MATCH_THINKING,
    JOURNEY_EVIDENCE_CONTEXT_MESSAGES,
    thinking_to_use,
)
from companion.core.ports import Clock, Embedder, Repositories
from companion.core.transcripts import to_transcript_lines
from companion.core.usage import UsageRecordingChatModel

logger = logging.getLogger(__name__)

MESSAGES_SHOWN = 20
FILLED_SINCE_LAST_MESSAGE = (
    f"Journey gaps their words filled since their last message, {WITH_CONTEXT}"
)


def describe_for_gap_match(
    gaps: Sequence[JourneyGap],
    messages: Sequence[ConversationMessage],
    latest: Sequence[ConversationMessage],
    time_zone: str | None,
) -> str:
    """Write what the Gap Match call is given.

    Args:
        gaps: The gaps that passed the closeness bar.
        messages: The Conversation's messages, oldest first.
        latest: The User's texts the reply answered.
        time_zone: The User's IANA time zone, for Replied-to Texts.

    Returns:
        The numbered gaps, the Conversation's latest messages and the
        User's latest message.
    """
    latest_text = "\n".join(message.content for message in latest)
    return (
        f"Journey gaps their latest message came close to:\n"
        f"{describe_gaps_to_match(gaps)}\n\n"
        f"The Conversation so far:\n"
        f"{to_transcript_lines(list(messages[-MESSAGES_SHOWN:]), time_zone)}\n\n"
        f"Their latest message:\n{latest_text}"
    )


class GapMatcher:
    """Keeps Gap notes after each reply, and shows the new ones to the next."""

    def __init__(
        self,
        repositories: Repositories,
        chat_model: UsageRecordingChatModel,
        embedder: Embedder,
        clock: Clock,
    ) -> None:
        """Set up the matcher.

        Args:
            repositories: Where Conversations, Journeys, Formulations,
                Direction records and Gap notes are stored.
            chat_model: Decides whether a gap is filled and records the
                tokens used.
            embedder: Embeds the User's latest texts and the gaps, to
                compare them by meaning.
            clock: Tells the current time.
        """
        self._repositories = repositories
        self._chat_model = chat_model
        self._embedder = embedder
        self._clock = clock

    def match(self, snapshot: UserSnapshot, conversation_id: UUID) -> list[GapNote]:
        """Keep a Gap note for each gap the User's latest texts filled.

        No call is made when they have no open gap outside the reply's
        Journey, or none is close enough in meaning to their latest texts.
        A failed embedding or call is logged and keeps nothing.

        Args:
            snapshot: The User who was just answered.
            conversation_id: The Conversation the reply was sent in.

        Returns:
            The Gap notes kept.
        """
        repositories = self._repositories
        user_id = snapshot.user.id
        messages = repositories.conversations.list_messages(conversation_id)
        latest = latest_user_texts(messages)
        journeys = repositories.journeys.list_for_user(user_id)
        if not latest or not journeys:
            return []
        records = repositories.directions.list_for_conversation(conversation_id)
        current = records[-1] if records else None
        formulations = formulations_by_id(repositories, user_id)
        gaps = open_gaps(
            journeys,
            formulations,
            journey_plain_names(journeys, formulations),
            current.journey_id if current is not None else None,
        )
        passing = self._close_enough(snapshot, gaps, latest)
        if not passing:
            return []
        filled = self._ask(
            snapshot,
            describe_for_gap_match(passing, messages, latest, snapshot.user.time_zone),
            passing,
            latest,
        )
        return self._keep_notes(snapshot, filled, messages, current)

    def _keep_notes(
        self,
        snapshot: UserSnapshot,
        filled: Sequence[FilledGap],
        messages: Sequence[ConversationMessage],
        current: DirectionRecord | None,
    ) -> list[GapNote]:
        """Save a Gap note for each filled gap not kept already.

        Args:
            snapshot: The User who was just answered.
            filled: The gaps the call found filled, checked.
            messages: The Conversation's messages, oldest first.
            current: The Direction record of the reply; None for none.

        Returns:
            The notes saved; a quote with no message of theirs holding it,
            or one kept already for the same gap, is left out.
        """
        if not filled:
            return []
        conversation_id = messages[-1].conversation_id
        kept = self._repositories.gap_notes.list_for_conversation(conversation_id)
        context_size = snapshot.settings.get(JOURNEY_EVIDENCE_CONTEXT_MESSAGES)
        notes: list[GapNote] = []
        for filled_gap in filled:
            context = evidence_context_for(
                list(messages), filled_gap.quote, filled_gap.note, context_size
            )
            if context is None or not is_new_note(filled_gap, [*kept, *notes]):
                continue
            note = GapNote(
                id=uuid4(),
                user_id=snapshot.user.id,
                journey_id=filled_gap.gap.journey_id,
                journey_step_id=filled_gap.gap.journey_step_id,
                conversation_id=conversation_id,
                direction_id=current.id if current is not None else None,
                kind=filled_gap.gap.kind,
                gap=filled_gap.gap.text,
                quote=filled_gap.quote,
                context=context,
                made_at=self._clock.now(),
            )
            self._repositories.gap_notes.add(note)
            notes.append(note)
        return notes

    def filled_since_last_message(
        self, snapshot: UserSnapshot, conversation_id: UUID
    ) -> str:
        """Write the Gap notes kept since the User's last message was answered.

        Args:
            snapshot: The User being answered.
            conversation_id: The Conversation being replied in.

        Returns:
            The notes, each with its Journey, gap, quote, note and exchange,
            for the Understanding and the Director; "" when there are none.
        """
        repositories = self._repositories
        records = repositories.directions.list_for_conversation(conversation_id)
        notes = notes_since_last_message(
            repositories.gap_notes.list_for_conversation(conversation_id),
            records[-1].id if records else None,
        )
        return describe_gap_notes_for(
            repositories, snapshot.user.id, FILLED_SINCE_LAST_MESSAGE, notes
        )

    def _close_enough(
        self,
        snapshot: UserSnapshot,
        gaps: Sequence[JourneyGap],
        latest: Sequence[ConversationMessage],
    ) -> list[JourneyGap]:
        """Keep the gaps close enough in meaning to the User's latest texts.

        Each gap is as close as the closest sentence of the texts.

        Args:
            snapshot: The User who was just answered.
            gaps: Their open gaps.
            latest: Their texts the reply answered.

        Returns:
            The gaps at or over the Admin-set bar, closest first; none when
            there are no gaps or embedding failed.
        """
        if not gaps:
            return []
        try:
            sentences = [
                self._embedder.embed_query(sentence)
                for sentence in sentences_to_compare(latest)
            ]
            passages = self._embedder.embed_passages([gap.text for gap in gaps])
        except Exception:
            logger.exception("Could not embed for the Gap Match; keeping nothing")
            return []
        return gaps_passing_bar(
            gaps,
            [
                max(closeness(sentence, passage) for sentence in sentences)
                for passage in passages
            ],
            snapshot.settings.get(GAP_MATCH_CLOSENESS_PERCENT),
        )

    def _ask(
        self,
        snapshot: UserSnapshot,
        description: str,
        gaps: Sequence[JourneyGap],
        latest: Sequence[ConversationMessage],
    ) -> list[FilledGap]:
        """Ask the model which gaps the User's latest texts filled.

        Args:
            snapshot: The User who was just answered.
            description: What the call is given.
            gaps: The gaps it is shown, numbered from 1.
            latest: The User's texts the reply answered.

        Returns:
            The gaps filled, checked; none if the call failed.
        """
        settings = snapshot.settings
        try:
            answer = self._chat_model.generate(
                snapshot=snapshot,
                step=ModelStep.GAP_MATCH,
                model=settings.get(GAP_MATCH_MODEL),
                thinking=thinking_to_use(settings, GAP_MATCH_MODEL, GAP_MATCH_THINKING),
                instructions=settings.get(GAP_MATCH_PROMPT),
                history=[ChatLine(role=ChatRole.USER, text=description)],
            )
        except Exception:
            logger.exception("The Gap Match call failed; keeping nothing")
            return []
        return read_gap_match_answer(answer, gaps, latest)
