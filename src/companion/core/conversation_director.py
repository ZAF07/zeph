"""The Conversation Director: picks what each reply is for (ADR-0044).

After the Understanding, code lists the Journeys the Director may pick and
goes Casual without asking it when the User is struggling, the Safeguard was
set off in the Conversation, or no Journey could be picked. Otherwise one
model call picks Casual or one listed Journey's stage, with a one-line
reason; a failed or unreadable call keeps the current Direction while its
Journey may still be picked. The Director also says whether the latest
message drifted from the current Journey's stage: code counts it and holds
the Journey, so its Stage Planner pulls the User back up to the Admin-set
limit, and on the next Drift the reply asks whether they want to go on now
or come back another time.
A Journey nudge the last Casual reply made is shown too, and the Journey the
User picks from it is carried on (`journey_nudges`). Code marks at most one
listed Journey as the Due Journey, which Zeph should start or carry on at the
next Opening; once a Journey reaches a natural stop in the Conversation, none
is due for the rest of it. One due for 2 Conversations without being taken is
overdue: the Director takes it at the first calm message. While a commitment
follow-up to ask by today is still waiting, it goes first and none is due.
Every reply gets a Direction record. The rules are in `direction_rules`.
"""

import logging
from collections.abc import Mapping, Sequence
from datetime import datetime
from uuid import UUID, uuid4

from companion.core.curiosities import CuriosityRaiser
from companion.core.direction_rules import (
    NATURAL_STOP_NOTE,
    SUMMARY_REASON,
    DirectionChoice,
    DueFacts,
    ListedJourney,
    ListingFacts,
    commitment_goes_first,
    count_turns,
    decide_drift,
    describe_direction_record,
    describe_listed_journey,
    due_is_overdue,
    due_journey,
    fallback_choice,
    handoff_choice,
    hold_for_commitment,
    journeys_to_list,
    mark_due,
    marked_due_id,
    name_direction,
    reached_natural_stop,
    read_director_choice,
    skip_reason,
    turns_held,
)
from companion.core.formulation_rules import (
    EvidenceCounts,
    count_evidence_by_formulation,
    counts_for,
    ready_to_share,
)
from companion.core.journey_nudges import JourneyNudger, describe_nudge_for_director
from companion.core.journey_rules import limits_from as journey_limits_from
from companion.core.journeys import (
    formulations_by_id,
    invited_journey_ids,
    journey_cap_reached,
    journey_names,
)
from companion.core.memory_retrieval import format_local_time
from companion.core.models import (
    ChatLine,
    ChatRole,
    Direction,
    DirectionRecord,
    Formulation,
    Journey,
    JourneyNudge,
    JourneyStage,
    ModelStep,
    Tier,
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

DIRECT_ASK_OPTION = (
    "Direct ask: they are on the Act Tier, so they may ask Zeph for help with "
    "something about themselves. Pick it when their latest message asks for "
    'help ("what can I do about always saying yes?", "how do I stop putting '
    'things off?") or answers the choice Zeph offered them on it: answer '
    '{"direction": "act", "direct_ask": true, "journey": null}. A general '
    "question or a passing mention is not an ask."
)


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
    may_direct_ask: bool = False,
    nudge_section: str = "",
    natural_stop: bool = False,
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
        may_direct_ask: Whether it may pick a Direct ask (an Act Tier
            User's).
        nudge_section: The Journey nudge the last reply made, written out;
            "" for none.
        natural_stop: Whether a Journey reached a natural stop in this
            Conversation, so none is due for the rest of it.

    Returns:
        The time, the Understanding, any Journey gaps filled since their
        last message, the current Direction, the earlier Directions, the
        Journeys it may pick (the Due Journey marked), a natural stop, a
        Journey nudge the last reply made, the Direct ask when it may pick
        one and the recent messages.
    """
    earlier_lines = "\n".join(
        describe_direction_record(record, names) for record in earlier
    )
    journey_lines = "\n".join(describe_listed_journey(item) for item in listed)
    gaps_section = f"{gaps_filled}\n\n" if gaps_filled else ""
    direct_ask_section = f"{DIRECT_ASK_OPTION}\n\n" if may_direct_ask else ""
    stop_section = f"{NATURAL_STOP_NOTE}\n\n" if natural_stop else ""
    return (
        f"Time where they are: {format_local_time(snapshot.local_now)}\n\n"
        f"The Understanding of their latest message:\n"
        f"{describe_understanding(understanding.form)}\n\n"
        f"{gaps_section}"
        f"{describe_current_direction(earlier[-1] if earlier else None, names)}\n\n"
        f"Earlier Directions in this Conversation, oldest first:\n"
        f"{earlier_lines or 'None yet.'}\n\n"
        f"Journeys you may pick:\n{journey_lines or 'None.'}\n\n"
        f"{stop_section}"
        f"{nudge_section}"
        f"{direct_ask_section}"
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
        nudger: JourneyNudger,
        curiosity_raiser: CuriosityRaiser,
    ) -> None:
        """Set up the Director.

        Args:
            repositories: Where Journeys, Formulations, Curiosities, Safeguard
                Events and Direction records are stored.
            chat_model: Picks the Direction and records the tokens used.
            clock: Tells the current time.
            nudger: Finds a Journey nudge the last reply made, and keeps the
                Journey the User picked from it.
            curiosity_raiser: Lists the Curiosities the Casual reply may ask
                now, so a commitment follow-up to ask by today goes first.
        """
        self._repositories = repositories
        self._chat_model = chat_model
        self._clock = clock
        self._nudger = nudger
        self._curiosity_raiser = curiosity_raiser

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
        Safeguard was set off), so the reply sums it up; so too the
        Direction their choice on a Direct ask leads to, right after it. A
        Journey gap their words filled since their last message is shown to
        the Director as a reason to change to that Journey's stage. An Act
        Tier User's Director may also pick a Direct ask, so it is asked
        even when no Journey could be picked. A Drift the Director names is
        counted by `decide_drift`. A Journey nudge the last Casual reply
        made is shown to the Director, its Journeys may be picked past the
        weekly cap, and a pick of one accepts the nudge and un-pauses it.
        The Due Journey is marked in the list, so the Director starts or
        carries it on at an Opening; none after a natural stop, nor while a
        commitment follow-up goes first, when a pick that would start or
        move to another Journey becomes Casual. An overdue one is marked so, and
        the record keeps which Journey was due, so the Conversation-end step
        can count it.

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
        may_direct_ask = snapshot.tier.includes(Tier.ACT)
        handoff = (
            None
            if struggling or safeguard_set_off
            else self._handoff(current, conversation_id)
        )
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
        nudge = (
            None
            if struggling or safeguard_set_off
            else self._nudger.pending_for_director(conversation_id, current)
        )
        drift_limit = snapshot.settings.get(JOURNEY_DRIFT_LIMIT)
        natural_stop = reached_natural_stop(journeys, earlier, drift_limit)
        may_list_journeys = not (
            struggling or safeguard_set_off or not journeys or owed_summary or handoff
        )
        commitment_first = may_list_journeys and self._commitment_goes_first(
            snapshot, conversation_id
        )
        listed = (
            self._list(
                snapshot,
                journeys,
                formulations,
                names,
                current,
                now,
                nudge,
                natural_stop,
                commitment_first,
            )
            if may_list_journeys
            else []
        )
        reason = skip_reason(struggling, safeguard_set_off, listed, may_direct_ask)
        if owed_summary is not None:
            reason = SUMMARY_REASON
            choice = DirectionChoice(Direction.UNDERSTAND, owed_summary.id, reason)
        elif handoff is not None:
            reason = handoff.reason
            choice = handoff
        elif reason is not None:
            choice = DirectionChoice(Direction.CASUAL, None, reason)
        else:
            description = describe_for_director(
                snapshot,
                understanding,
                earlier,
                listed,
                names,
                recent,
                gaps_filled,
                may_direct_ask,
                describe_nudge_for_director(nudge, listed),
                natural_stop,
            )
            asked = self._ask(snapshot, description, listed, may_direct_ask)
            choice = hold_for_commitment(
                asked
                if asked is not None
                else fallback_choice(current, listed, may_direct_ask),
                current,
                commitment_first,
            )
        drift = decide_drift(choice, current, earlier, listed, drift_limit)
        choice = drift.choice
        if nudge is not None:
            self._nudger.accept_if_picked(nudge, choice.journey_id)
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
            direct_ask=choice.direct_ask,
            due_journey_id=marked_due_id(listed),
        )
        self._repositories.directions.add(record)
        return record

    def _handoff(
        self, current: DirectionRecord | None, conversation_id: UUID
    ) -> DirectionChoice | None:
        """Find the Direction a Direct ask choice just made leads to.

        Args:
            current: The Conversation's latest Direction record; None for none.
            conversation_id: The Conversation being replied in.

        Returns:
            That Direction; None when the latest reply wasn't a Direct ask
            they chose on, or its Journey is gone.
        """
        if current is None or not current.direct_ask:
            return None
        records = self._repositories.direct_asks.list_for_conversation(conversation_id)
        choice = handoff_choice(current, records[-1] if records else None)
        if (
            choice is not None
            and choice.direction != Direction.CASUAL
            and choice.journey_id is None
        ):
            return None
        return choice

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
        nudge: JourneyNudge | None,
        natural_stop: bool,
        commitment_first: bool,
    ) -> list[ListedJourney]:
        """List the Journeys the Director may pick now, the Due Journey marked.

        Args:
            snapshot: The User being answered.
            journeys: Their Journeys.
            formulations: Their Formulations, by ID.
            names: The Journeys' plain names, by ID.
            current: The Conversation's latest Direction record; None for none.
            now: The current time.
            nudge: The Journey nudge the last reply made; None for none.
                Its Journeys may be picked past the weekly cap.
            natural_stop: Whether a Journey reached a natural stop in this
                Conversation, so none is due.
            commitment_first: Whether a commitment follow-up to ask by today
                goes first, so no Journey is due.

        Returns:
            The Journeys code allows, numbered from 1, with the Due Journey
            marked, and marked overdue when it is.
        """
        counts_by_id = count_evidence_by_formulation(
            self._repositories.formulations.list_assessed(snapshot.user.id)
        )
        listed = journeys_to_list(
            journeys,
            ListingFacts(
                names=names,
                ready_ids=self._ready_ids(
                    snapshot, journeys, formulations, counts_by_id
                ),
                invited_ids=invited_journey_ids(
                    self._repositories, snapshot.user.id, journeys
                ),
                nudged_ids=nudge.journey_ids if nudge is not None else (),
            ),
            snapshot.tier,
            now,
            journey_cap_reached(self._repositories, snapshot, now),
            current.journey_id if current is not None else None,
        )
        supporting = {
            journey.id: counts_for(
                formulations[journey.formulation_id], counts_by_id
            ).supporting
            for journey in journeys
            if journey.formulation_id is not None
            and journey.formulation_id in formulations
        }
        due_id = due_journey(
            journeys,
            listed,
            DueFacts(
                supporting,
                journey_limits_from(snapshot.settings).active_at_once,
                natural_stop,
                commitment_first,
            ),
            now,
        )
        return mark_due(listed, due_id, due_is_overdue(journeys, due_id))

    def _commitment_goes_first(
        self, snapshot: UserSnapshot, conversation_id: UUID
    ) -> bool:
        """Say whether a commitment follow-up goes before the Due Journey now.

        Only while the Casual reply may ask it: it is among the Curiosities
        the Curiosity raiser offers now, so the Curiosities Feature, the
        per-Conversation limit, the pace and the back-off after brush-offs
        all allow it. Struggling never gets here: code goes Casual first.

        Args:
            snapshot: The User being answered.
            conversation_id: The Conversation being replied in.

        Returns:
            True when an offered, waiting commitment follow-up's "ask by"
            day is today in their time zone.
        """
        offered = self._curiosity_raiser.due(
            snapshot, conversation_id, struggling=False
        ).offered
        return commitment_goes_first(
            [item.curiosity for item in offered], snapshot.today
        )

    def _ready_ids(
        self,
        snapshot: UserSnapshot,
        journeys: Sequence[Journey],
        formulations: Mapping[UUID, Formulation],
        counts_by_id: Mapping[UUID, EvidenceCounts],
    ) -> set[UUID]:
        """Find the Understand Journeys whose Formulation is ready to share.

        Args:
            snapshot: The User being answered.
            journeys: Their Journeys.
            formulations: Their Formulations, by ID.
            counts_by_id: Each Formulation's evidence counts, by its ID.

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
        return {
            journey_id
            for journey_id, formulation in understand.items()
            if ready_to_share(
                formulation, counts_for(formulation, counts_by_id), published
            )
        }

    def _ask(
        self,
        snapshot: UserSnapshot,
        description: str,
        listed: Sequence[ListedJourney],
        may_direct_ask: bool,
    ) -> DirectionChoice | None:
        """Ask the model to pick the Direction.

        Args:
            snapshot: The User being answered.
            description: What the Director is given.
            listed: The Journeys it may pick.
            may_direct_ask: Whether it may pick a Direct ask.

        Returns:
            The checked choice; None if the call failed or the answer can't
            be read or picks what it may not.
        """
        try:
            answer = ask_director_model(self._chat_model, snapshot, description)
        except Exception:
            logger.exception("The Director's call failed; using the fallback Direction")
            return None
        choice = read_director_choice(answer, listed, may_direct_ask)
        if choice is None:
            logger.warning(
                "The Director's answer couldn't be read or picked what it may not; "
                "using the fallback Direction"
            )
        return choice
