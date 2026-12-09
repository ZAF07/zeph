"""The Conversation Director: picks what each reply is for (ADR-0044).

After the Understanding, code lists the Journeys the Director may pick and
goes Casual without asking it when the User is struggling, the Safeguard was
set off in the Conversation, or no Journey could be picked. Otherwise one
model call picks Casual or one listed Journey's stage, with a one-line
reason; a failed or unreadable call keeps the current Direction while its
Journey may still be picked. The Director also says whether the latest
message drifted from the current Journey's stage: code counts it, holds the
Journey so its Stage Planner pulls the User back up to the Admin-set limit,
and on the next Drift goes Casual and counts a brush-off on that Journey.
Every reply gets a Direction record. The rules are in `direction_rules`.
"""

import logging
from collections.abc import Mapping, Sequence
from datetime import datetime
from uuid import UUID, uuid4

from companion.core.direction_rules import (
    SUMMARY_REASON,
    DirectionChoice,
    DriftDecision,
    ListedJourney,
    ListingFacts,
    count_turns,
    decide_drift,
    describe_direction_record,
    describe_listed_journey,
    fallback_choice,
    journeys_to_list,
    name_direction,
    read_director_choice,
    skip_reason,
    turns_held,
)
from companion.core.formulation_rules import (
    count_evidence_by_formulation,
    counts_for,
    ready_to_share,
)
from companion.core.formulation_rules import (
    limits_from as formulation_limits_from,
)
from companion.core.journey_rules import apply_brush_off, plain_name_from
from companion.core.journeys import formulations_by_id, journey_cap_reached
from companion.core.memory_retrieval import format_local_time
from companion.core.models import (
    ChatLine,
    ChatRole,
    CuriosityState,
    Direction,
    DirectionRecord,
    Formulation,
    Journey,
    JourneyStage,
    ModelStep,
    Understanding,
    UserSnapshot,
)
from companion.core.platform_settings import (
    CONVERSATION_DIRECTOR_MODEL,
    CONVERSATION_DIRECTOR_PROMPT,
    CONVERSATION_DIRECTOR_THINKING,
    JOURNEY_DRIFT_LIMIT,
    thinking_to_use,
)
from companion.core.ports import Clock, Repositories
from companion.core.recent_messages import RecentMessages, describe_recent_messages
from companion.core.recognition_rules import summary_due_journey
from companion.core.understanding import (
    describe_understanding,
    newest_incoming_message_id,
)
from companion.core.usage import UsageRecordingChatModel

logger = logging.getLogger(__name__)


def journey_names(
    journeys: Sequence[Journey], formulations: Mapping[UUID, Formulation]
) -> dict[UUID, str]:
    """Name each Journey that has a Formulation, in the User's terms.

    Args:
        journeys: The User's Journeys.
        formulations: Their Formulations, by ID.

    Returns:
        Each named Journey's plain name, by Journey ID.
    """
    names = {}
    for journey in journeys:
        formulation = (
            formulations.get(journey.formulation_id) if journey.formulation_id else None
        )
        if formulation is not None:
            names[journey.id] = formulation.plain_name or plain_name_from(
                formulation.hypothesis
            )
    return names


def describe_current_direction(
    current: DirectionRecord | None, names: Mapping[UUID, str]
) -> str:
    """Write the current Direction as the Director reads it.

    Args:
        current: The Conversation's latest Direction record; None for none.
        names: The Journeys' plain names, by ID.

    Returns:
        E.g. "Current Direction: Reflect on Saying yes first, held 2 turns;
        drift count 0."
    """
    if current is None:
        return "Current Direction: none yet, this is the Conversation's first reply."
    if current.turns_held == 0:
        return (
            f"Current Direction: {name_direction(current, names)}, set by the "
            f"Follow-up Zeph sent at the time they agreed; this is their reply."
        )
    return (
        f"Current Direction: {name_direction(current, names)}, held "
        f"{count_turns(current.turns_held)}; drift count {current.drift_count}."
    )


def describe_for_director(
    snapshot: UserSnapshot,
    understanding: Understanding,
    earlier: Sequence[DirectionRecord],
    listed: Sequence[ListedJourney],
    names: Mapping[UUID, str],
    recent: RecentMessages,
    gaps_filled: str = "",
) -> str:
    """Write what the Director is given.

    It is never given a step's goal or details, Curiosities or Learning
    Aims.

    Args:
        snapshot: The User being answered.
        understanding: The Understanding of their latest message.
        earlier: This Conversation's earlier Direction records, oldest
            first.
        listed: The Journeys it may pick.
        names: The Journeys' plain names, by ID.
        recent: The Recent Messages.
        gaps_filled: The Journey gaps their words filled since their last
            message, written out; "" for none.

    Returns:
        The time, the Understanding, any Journey gaps filled since their
        last message, the current Direction, the earlier Directions, the
        Journeys it may pick and the recent messages.
    """
    earlier_lines = "\n".join(
        describe_direction_record(record, names) for record in earlier
    )
    journey_lines = "\n".join(describe_listed_journey(item) for item in listed)
    gaps_section = f"{gaps_filled}\n\n" if gaps_filled else ""
    return (
        f"Time where they are: {format_local_time(snapshot.local_now)}\n\n"
        f"The Understanding of their latest message:\n"
        f"{describe_understanding(understanding.form)}\n\n"
        f"{gaps_section}"
        f"{describe_current_direction(earlier[-1] if earlier else None, names)}\n\n"
        f"Earlier Directions in this Conversation, oldest first:\n"
        f"{earlier_lines or 'None yet.'}\n\n"
        f"Journeys you may pick:\n{journey_lines}\n\n"
        f"{describe_recent_messages(recent, snapshot.user.time_zone)}"
    )


def ask_director_model(
    chat_model: UsageRecordingChatModel, snapshot: UserSnapshot, description: str
) -> str:
    """Make the Director's model call, with its prompt, model and thinking.

    Args:
        chat_model: Makes the call and records the tokens used.
        snapshot: The User being answered, with the Platform Settings.
        description: What the Director is given.

    Returns:
        The model's answer, not yet read.
    """
    settings = snapshot.settings
    return chat_model.generate(
        snapshot=snapshot,
        step=ModelStep.CONVERSATION_DIRECTOR,
        model=settings.get(CONVERSATION_DIRECTOR_MODEL),
        thinking=thinking_to_use(
            settings,
            CONVERSATION_DIRECTOR_MODEL,
            CONVERSATION_DIRECTOR_THINKING,
        ),
        instructions=settings.get(CONVERSATION_DIRECTOR_PROMPT),
        history=[ChatLine(role=ChatRole.USER, text=description)],
    )


class ConversationDirector:
    """Picks the Direction for each reply, and keeps a record of it."""

    def __init__(
        self,
        repositories: Repositories,
        chat_model: UsageRecordingChatModel,
        clock: Clock,
    ) -> None:
        """Set up the Director.

        Args:
            repositories: Where Journeys, Formulations, Curiosities, Safeguard
                Events and Direction records are stored.
            chat_model: Picks the Direction and records the tokens used.
            clock: Tells the current time.
        """
        self._repositories = repositories
        self._chat_model = chat_model
        self._clock = clock

    def direct(
        self,
        snapshot: UserSnapshot,
        understanding: Understanding,
        recent: RecentMessages,
        gaps_filled: str = "",
    ) -> DirectionRecord:
        """Pick and save the Direction for the reply to the newest Message.

        While a recognised Formulation is owed its summary, code picks its
        Understand Journey with no call (unless they are struggling or the
        Safeguard was set off), so the reply sums it up. A Journey gap
        their words filled since their last message is shown to the
        Director as a reason to change to that Journey's stage. A Drift the
        Director names is counted by `decide_drift`; a drift-out is saved
        with its brush-off on the Journey, in one transaction.

        Args:
            snapshot: The User being answered.
            understanding: The Understanding of their latest message.
            recent: The Recent Messages, ending with the Message.
            gaps_filled: The Journey gaps their words filled since their
                last message, written out; "" for none.

        Returns:
            The saved Direction record.
        """
        conversation_id = recent.conversation_id
        earlier = self._repositories.directions.list_for_conversation(conversation_id)
        current = earlier[-1] if earlier else None
        now = self._clock.now()
        struggling = understanding.form.struggling
        safeguard_set_off = self._safeguard_set_off(snapshot, conversation_id)
        journeys = self._repositories.journeys.list_for_user(snapshot.user.id)
        formulations = (
            formulations_by_id(self._repositories, snapshot.user.id) if journeys else {}
        )
        names = journey_names(journeys, formulations)
        owed_summary = (
            None
            if struggling or safeguard_set_off
            else summary_due_journey(journeys, formulations)
        )
        listed = (
            []
            if struggling or safeguard_set_off or not journeys or owed_summary
            else self._list(snapshot, journeys, formulations, names, current, now)
        )
        reason = skip_reason(struggling, safeguard_set_off, listed)
        if owed_summary is not None:
            reason = SUMMARY_REASON
            choice = DirectionChoice(Direction.UNDERSTAND, owed_summary.id, reason)
        elif reason is not None:
            choice = DirectionChoice(Direction.CASUAL, None, reason)
        else:
            description = describe_for_director(
                snapshot, understanding, earlier, listed, names, recent, gaps_filled
            )
            asked = self._ask(snapshot, description, listed)
            choice = asked if asked is not None else fallback_choice(current, listed)
        drift = decide_drift(
            choice,
            current,
            earlier,
            listed,
            snapshot.settings.get(JOURNEY_DRIFT_LIMIT),
        )
        choice = drift.choice
        record = DirectionRecord(
            id=uuid4(),
            user_id=snapshot.user.id,
            conversation_id=conversation_id,
            message_id=newest_incoming_message_id(recent.messages),
            direction=choice.direction,
            journey_id=choice.journey_id,
            reason=choice.reason,
            turns_held=turns_held(current, choice),
            drift_count=drift.drift_count,
            asked_director=reason is None,
            made_at=now,
            drifted=drift.counted,
        )
        self._save(record, drift, journeys, now)
        return record

    def _save(
        self,
        record: DirectionRecord,
        drift: DriftDecision,
        journeys: Sequence[Journey],
        now: datetime,
    ) -> None:
        """Save the Direction record, with a drift-out's brush-off if any.

        The Journey drifted out of keeps its step as it is, with what is
        known and missing kept (its Stage Planner forms, step evidence and
        Gap notes), and gets one brush-off; two pause it until the User
        raises it.

        Args:
            record: The Direction record.
            drift: The drift decision it was made from.
            journeys: The User's Journeys.
            now: The current time.
        """
        journey = next(
            (item for item in journeys if item.id == drift.drifted_out_of), None
        )
        with self._repositories.transaction() as transaction:
            transaction.repositories.directions.add(record)
            if journey is not None:
                transaction.repositories.journeys.save(apply_brush_off(journey, now))

    def _safeguard_set_off(self, snapshot: UserSnapshot, conversation_id: UUID) -> bool:
        """Say whether the Safeguard was set off in this Conversation.

        Args:
            snapshot: The User being answered.
            conversation_id: The Conversation being replied in.

        Returns:
            True when a Safeguard Event happened since it started.
        """
        conversation = self._repositories.conversations.get_latest_for_user(
            snapshot.user.id
        )
        if conversation is None or conversation.id != conversation_id:
            return False
        return self._repositories.safeguard_events.happened_from(
            snapshot.user.id, conversation.started_at
        )

    def _list(
        self,
        snapshot: UserSnapshot,
        journeys: Sequence[Journey],
        formulations: Mapping[UUID, Formulation],
        names: Mapping[UUID, str],
        current: DirectionRecord | None,
        now: datetime,
    ) -> list[ListedJourney]:
        """List the Journeys the Director may pick now.

        Args:
            snapshot: The User being answered.
            journeys: Their Journeys.
            formulations: Their Formulations, by ID.
            names: The Journeys' plain names, by ID.
            current: The Conversation's latest Direction record; None for none.
            now: The current time.

        Returns:
            The Journeys code allows, numbered from 1.
        """
        return journeys_to_list(
            journeys,
            ListingFacts(
                names=names,
                ready_ids=self._ready_ids(snapshot, journeys, formulations, now),
                invited_ids=self._invited_ids(snapshot, journeys),
            ),
            snapshot.tier,
            now,
            journey_cap_reached(self._repositories, snapshot, now),
            current.journey_id if current is not None else None,
        )

    def _ready_ids(
        self,
        snapshot: UserSnapshot,
        journeys: Sequence[Journey],
        formulations: Mapping[UUID, Formulation],
        now: datetime,
    ) -> set[UUID]:
        """Find the Understand Journeys whose Formulation is ready to share.

        Args:
            snapshot: The User being answered.
            journeys: Their Journeys.
            formulations: Their Formulations, by ID.
            now: The current time.

        Returns:
            Those Journeys' IDs.
        """
        understand = {
            journey.id: formulations[journey.formulation_id]
            for journey in journeys
            if journey.stage == JourneyStage.UNDERSTAND
            and journey.formulation_id is not None
            and journey.formulation_id in formulations
        }
        if not understand:
            return set()
        users_formulations = list(formulations.values())
        counts_by_id = count_evidence_by_formulation(
            self._repositories.formulations.list_assessed(snapshot.user.id)
        )
        published = {
            entry.version_id
            for entry in self._repositories.knowledge_base.published(
                list(
                    {
                        formulation.knowledge_version_id
                        for formulation in users_formulations
                    }
                )
            )
        }
        limits = formulation_limits_from(snapshot.settings)
        return {
            journey_id
            for journey_id, formulation in understand.items()
            if ready_to_share(
                formulation,
                counts_for(formulation, counts_by_id),
                users_formulations,
                published,
                limits,
                now,
            )
        }

    def _invited_ids(
        self, snapshot: UserSnapshot, journeys: Sequence[Journey]
    ) -> set[UUID]:
        """Find the Journeys whose stage invitation is waiting or asked.

        Args:
            snapshot: The User being answered.
            journeys: Their Journeys.

        Returns:
            Those Journeys' IDs.
        """
        journey_by_step = {
            step.id: journey.id for journey in journeys for step in journey.steps
        }
        return {
            journey_by_step[curiosity.journey_step_id]
            for curiosity in self._repositories.curiosities.list_journey_invitations(
                snapshot.user.id
            )
            if curiosity.state != CuriosityState.CLOSED
            and curiosity.journey_step_id in journey_by_step
        }

    def _ask(
        self,
        snapshot: UserSnapshot,
        description: str,
        listed: Sequence[ListedJourney],
    ) -> DirectionChoice | None:
        """Ask the model to pick the Direction.

        Args:
            snapshot: The User being answered.
            description: What the Director is given.
            listed: The Journeys it may pick.

        Returns:
            The checked choice; None if the call failed or the answer can't
            be read or picks what it may not.
        """
        try:
            answer = ask_director_model(self._chat_model, snapshot, description)
        except Exception:
            logger.exception("The Director's call failed; using the fallback Direction")
            return None
        choice = read_director_choice(answer, listed)
        if choice is None:
            logger.warning(
                "The Director's answer couldn't be read or picked what it may not; "
                "using the fallback Direction"
            )
        return choice
