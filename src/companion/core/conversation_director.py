"""The Conversation Director: picks what each reply is for (ADR-0044).

After the Understanding, code lists the Journeys the Director may pick and
goes Casual without asking it when the User is overwhelmed, the Safeguard was
set off in the Conversation, or no Journey could be picked. Otherwise one
model call picks Casual or one listed Journey's stage, with a one-line
reason; a failed or unreadable call keeps the current Direction while its
Journey may still be picked. The Director also says whether the latest
message drifted from the current Journey's stage: code counts it and holds
the Journey, so its Stage Planner pulls the User back up to the Admin-set
limit, and on the next Drift the reply asks whether they want to go on now
or come back another time. Code marks at most one listed Journey as the
Due Journey, which Zeph should start or carry on at the next Opening; once
a Journey reaches a natural stop in the Conversation, none is due for the
rest of it. One due for 2 Conversations without being taken is overdue: the
Director takes it at the first calm message. While a commitment follow-up
to ask by today is still waiting, it goes first and none is due. So too
while a Promised Topic waits: the Director is shown it, no Journey is due,
and a pick that would start or move to another Journey becomes Casual, so
the Casual reply raises it. A Lead that waits to be asked comes next: the
Director is shown it, no Journey is due unless it is overdue, and a pick
that would start or move to another Journey becomes Casual, unless that
Journey is overdue or its agreed time has come. When code
goes Casual because they are upset, the Journey under way is held: the
record keeps it, it counts as current and is due at the next calm message,
and the Director is told it was paused because they were upset.
Every reply gets a Direction record. The rules are in `direction_rules`.
"""

import logging
from collections.abc import Mapping, Sequence
from uuid import UUID, uuid4

from companion.core.curiosities import NO_DUE_CURIOSITIES, CuriosityRaiser
from companion.core.direction_rules import (
    CHECK_IN_REASON,
    NATURAL_STOP_NOTE,
    SUMMARY_REASON,
    DirectionChoice,
    ListedJourney,
    commitment_goes_first,
    count_turns,
    decide_drift,
    describe_direction_record,
    describe_held_journey_for_director,
    describe_listed_journey,
    fallback_choice,
    handoff_choice,
    held_back_record,
    hold_for_commitment,
    hold_for_lead,
    hold_for_promised_topic,
    hold_on_journey_talk,
    marked_due_id,
    name_direction,
    pick_held_journey_id,
    read_director_choice,
    skip_reason,
    turns_held,
)
from companion.core.journey_manager import JourneyManager, WhatGoesFirst
from companion.core.leads import describe_lead_for_director
from companion.core.memory_retrieval import format_local_time
from companion.core.models import (
    ChatLine,
    ChatRole,
    Direction,
    DirectionRecord,
    ModelStep,
    NotNowReason,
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
from companion.core.promised_topics import describe_promised_topic_for_director
from companion.core.recent_messages import RecentMessages, describe_recent_messages
from companion.core.understanding import (
    describe_understanding,
    newest_incoming_message_id,
)
from companion.core.undo_log import UndoLog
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
    if current.turns_held == 0 and current.reason == CHECK_IN_REASON:
        return (
            f"Current Direction: {name_direction(current, names)}, set by the "
            f"Check-in Zeph sent on this Due Journey; this is their reply."
        )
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
    natural_stop: bool = False,
    promised_topic: str = "",
    lead: str = "",
) -> str:
    """Write what the Director is given.

    It is never given a step's goal or details, Curiosities or Learning
    Aims, but for the Promised Topic that comes before every Journey and
    the Lead that comes before the Due Journey.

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
        natural_stop: Whether a Journey reached a natural stop in this
            Conversation, so none is due for the rest of it.
        promised_topic: The note on the waiting Promised Topic
            (`describe_promised_topic_for_director`); "" for none.
        lead: The note on the waiting Lead (`describe_lead_for_director`);
            "" for none.

    Returns:
        The time, the Understanding, any Journey gaps filled since their
        last message, the current Direction, the earlier Directions, the
        Journeys it may pick (the Due Journey marked), the waiting
        Promised Topic, the waiting Lead, the Held Journey, a natural stop
        while no Journey
        is due, the Direct ask when it may pick one and the recent
        messages.
    """
    earlier_lines = "\n".join(
        describe_direction_record(record, names) for record in earlier
    )
    journey_lines = "\n".join(describe_listed_journey(item) for item in listed)
    gaps_section = f"{gaps_filled}\n\n" if gaps_filled else ""
    direct_ask_section = f"{DIRECT_ASK_OPTION}\n\n" if may_direct_ask else ""
    current = earlier[-1] if earlier else None
    held_note = describe_held_journey_for_director(
        current.held_journey_id if current is not None else None, listed
    )
    show_stop = natural_stop and marked_due_id(listed) is None
    stop_note = NATURAL_STOP_NOTE if show_stop else ""
    stop_section = "".join(
        f"{note}\n\n" for note in (promised_topic, lead, held_note, stop_note) if note
    )
    return (
        f"Time where they are: {format_local_time(snapshot.local_now)}\n\n"
        f"The Understanding of their latest message:\n"
        f"{describe_understanding(understanding.form)}\n\n"
        f"{gaps_section}"
        f"{describe_current_direction(current, names)}\n\n"
        f"Earlier Directions in this Conversation, oldest first:\n"
        f"{earlier_lines or 'None yet.'}\n\n"
        f"Journeys you may pick:\n{journey_lines or 'None.'}\n\n"
        f"{stop_section}"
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
        curiosity_raiser: CuriosityRaiser,
        journey_manager: JourneyManager,
    ) -> None:
        """Set up the Director.

        Args:
            repositories: Where Direct asks, Safeguard Events and Direction
                records are stored.
            chat_model: Picks the Direction and records the tokens used.
            clock: Tells the current time.
            curiosity_raiser: Lists the Curiosities the Casual reply may ask
                now, so a commitment follow-up to ask by today goes first.
            journey_manager: Lists the Journeys it may pick, the current
                and Due Journey marked, and the one owed its summary.
        """
        self._repositories = repositories
        self._chat_model = chat_model
        self._clock = clock
        self._curiosity_raiser = curiosity_raiser
        self._journey_manager = journey_manager

    def direct(
        self,
        snapshot: UserSnapshot,
        understanding: Understanding,
        recent: RecentMessages,
        undo_log: UndoLog,
        gaps_filled: str = "",
    ) -> DirectionRecord:
        """Pick and save the Direction for the reply to the newest Message.

        While a recognised Formulation is owed its summary, code picks its
        Understand Journey with no call (unless they are overwhelmed or the
        Safeguard was set off), so the reply sums it up; so too the
        Direction their choice on a Direct ask leads to, right after it. A
        Journey gap their words filled since their last message is shown to
        the Director as a reason to change to that Journey's stage. An Act
        Tier User's Director may also pick a Direct ask, so it is asked
        even when no Journey could be picked. A Drift the Director names is
        counted by `decide_drift`. The Due Journey is marked in the list,
        so the Director starts or carries it on at an Opening; none after a
        natural stop, nor while a commitment follow-up goes first, when a
        pick that would start or move to another Journey becomes Casual; so
        too while a Promised Topic waits, which the Director is shown.
        While a Lead waits to be asked, the Director is shown it too, only
        an overdue Journey is due, and a pick that would start or move to
        another Journey becomes Casual (`hold_for_lead`). An
        overdue one is marked so, and the record keeps which Journey was
        due, so the Conversation-end step can count it. Going Casual
        because they are upset holds the Journey under way (see
        `held_journey_id`): at the next calm message it counts as current
        and is due, even after a natural stop. While on a Journey, a Casual
        pick that names no reason to leave it keeps the Journey
        (`hold_on_journey_talk`).

        Args:
            snapshot: The User being answered.
            understanding: The Understanding of their latest message.
            recent: The Recent Messages, ending with the Message.
            undo_log: Takes the record back if the reply is dropped, so a
                dropped reply's Drift, turns held or natural stop never
                counts.
            gaps_filled: The Journey gaps their words filled since their
                last message, written out; "" for none.

        Returns:
            The saved Direction record.
        """
        conversation_id = recent.conversation_id
        earlier = self._repositories.directions.list_for_conversation(conversation_id)
        current = earlier[-1] if earlier else None
        now = self._clock.now()
        overwhelmed = understanding.form.overwhelmed
        safeguard_set_off = self._safeguard_set_off(snapshot, conversation_id)
        may_direct_ask = snapshot.tier.includes(Tier.ACT)
        handoff = (
            None
            if overwhelmed or safeguard_set_off
            else self._handoff(current, conversation_id)
        )
        journeys = self._journey_manager.for_conversation(
            snapshot, earlier, upset=overwhelmed or safeguard_set_off
        )
        names = journeys.names
        owed_summary = journeys.owed_summary
        drift_limit = snapshot.settings.get(JOURNEY_DRIFT_LIMIT)
        natural_stop = journeys.natural_stop
        may_list_journeys = not (
            overwhelmed
            or safeguard_set_off
            or not journeys.journeys
            or owed_summary
            or handoff
        )
        casual_would_ask = (
            self._curiosity_raiser.due(snapshot, conversation_id, overwhelmed=False)
            if may_list_journeys
            else NO_DUE_CURIOSITIES
        )
        commitment_first = commitment_goes_first(
            [item.curiosity for item in casual_would_ask.offered], snapshot.today
        )
        promised = casual_would_ask.promised
        lead_note = describe_lead_for_director(
            self._curiosity_raiser.lead_of_chat(casual_would_ask, conversation_id)
            if may_list_journeys
            else None
        )
        listed = (
            self._journey_manager.list_for_director(
                snapshot,
                journeys,
                current,
                WhatGoesFirst(
                    commitment=commitment_first,
                    promised_topic=promised is not None,
                    lead=bool(lead_note),
                ),
                now,
            )
            if may_list_journeys
            else []
        )
        reason = skip_reason(overwhelmed, safeguard_set_off, listed, may_direct_ask)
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
                natural_stop,
                describe_promised_topic_for_director(promised),
                lead_note,
            )
            asked = self._ask(snapshot, description, listed, may_direct_ask)
            picked = (
                asked
                if asked is not None
                else fallback_choice(current, listed, may_direct_ask)
            )
            kept = hold_on_journey_talk(picked, current, listed, natural_stop)
            choice = hold_for_lead(
                hold_for_promised_topic(
                    hold_for_commitment(kept, current, commitment_first),
                    current,
                    promised is not None,
                ),
                current,
                bool(lead_note),
                listed,
            )
        drift = decide_drift(choice, current, earlier, listed, drift_limit)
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
            direct_ask=choice.direct_ask,
            due_journey_id=marked_due_id(listed),
            held_journey_id=pick_held_journey_id(
                choice, current, listed, upset=overwhelmed or safeguard_set_off
            ),
        )
        self._repositories.directions.add(record)
        undo_log.add(lambda: self._repositories.directions.delete(record.id))
        return record

    def hold_back(
        self, record: DirectionRecord, not_now_reason: NotNowReason | None
    ) -> DirectionRecord:
        """Save a reply's Direction as Casual once its Stage Planner held back.

        See `held_back_record` for what is held and what counts.

        Args:
            record: The reply's saved Direction record, on a Journey's stage.
            not_now_reason: The valid reason the planner gave; None when it
                held back without one.

        Returns:
            The saved record, now Casual.
        """
        earlier = self._repositories.directions.list_for_conversation(
            record.conversation_id
        )
        before = [item for item in earlier if item.id != record.id]
        changed = held_back_record(
            record, before[-1] if before else None, not_now_reason
        )
        self._repositories.directions.replace(changed)
        return changed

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
