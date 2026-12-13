"""The Journey Manager: owns every Journey matter (ADR-0051, GRILL Q8).

It decides which Journeys the Director may pick for a reply and marks the
Due Journey, the one Zeph should start or carry on at the next Opening; it
keeps the current Journey (one per Conversation), the Journey owed its
summary and a natural stop; it finds the Due Journey a Check-in may start
or carry on; it keeps the weekly cap on Journeys Zeph starts, the due
count at Conversation end, and the stage invitations and steps the Stage
Planners' replies take. The Director only picks Casual or a listed
Journey; the Casual Planner never sees a Journey's work. The rules are in
`direction_rules` and `journey_rules`.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from companion.core.direction_rules import (
    DueFacts,
    ListedJourney,
    ListingFacts,
    due_is_overdue,
    due_journey,
    journey_name,
    journeys_to_list,
    mark_due,
    marked_due_id,
    next_due_count,
    ongoing_journey_id,
    reached_natural_stop,
)
from companion.core.formulation_rules import (
    count_evidence_by_formulation,
    counts_for,
)
from companion.core.journey_follow_up_rules import new_follow_up
from companion.core.journey_rules import (
    WEEK,
    OfferedStep,
    accept_invitation,
    apply_user_raised,
    ask_for,
    formulation_of,
    is_started,
    is_woven_follow_up,
    limits_from,
    next_step,
    raiser_for,
    start_step,
    weekly_cap_reached,
    zeph_asks_this_week,
)
from companion.core.journeys import formulations_by_id, journey_names
from companion.core.models import (
    DirectionRecord,
    Formulation,
    Journey,
    JourneyAskRaiser,
    Pattern,
    PatternStatus,
    UserSnapshot,
)
from companion.core.patterns import shown_status
from companion.core.platform_settings import JOURNEY_DRIFT_LIMIT, PATTERN_FADE
from companion.core.ports import Clock, Repositories
from companion.core.promised_topics import promised_topics_due
from companion.core.understand_states import summary_due_journey


@dataclass(frozen=True)
class DueJourney:
    """The Due Journey, with what a Check-in needs to write about it.

    Attributes:
        journey: The Journey.
        name: Its short plain name, in the User's terms.
        formulation: Its Formulation; None when it has none.
    """

    journey: Journey
    name: str
    formulation: Formulation | None


@dataclass(frozen=True)
class ConversationJourneys:
    """The User's Journeys as they stand for one reply.

    Attributes:
        journeys: Their Journeys.
        formulations: Their Formulations, by ID; empty when they have no
            Journey.
        names: The Journeys' plain names, by ID.
        owed_summary: The Understand Journey whose recognised Formulation is
            owed its summary; None for none, or while they are upset.
        natural_stop: Whether a Journey reached a natural stop in this
            Conversation, so none is due for the rest of it.
    """

    journeys: Sequence[Journey]
    formulations: Mapping[UUID, Formulation]
    names: Mapping[UUID, str]
    owed_summary: Journey | None
    natural_stop: bool


@dataclass(frozen=True)
class WhatGoesFirst:
    """What comes before the Due Journey in this reply.

    Attributes:
        commitment: A commitment follow-up to ask by today, so no Journey
            is due.
        promised_topic: A waiting Promised Topic, so no Journey is due.
        lead: A Lead that waits to be asked, so no Journey is due unless it
            is overdue.
    """

    commitment: bool = False
    promised_topic: bool = False
    lead: bool = False


NOTHING_FIRST = WhatGoesFirst()


class JourneyManager:
    """Owns the User's Journeys: the current and Due one, starts and the cap."""

    def __init__(self, repositories: Repositories, clock: Clock) -> None:
        """Set up the Journey Manager.

        Args:
            repositories: Where Journeys, their asks, Follow-ups,
                Formulations, Observations, Patterns, Curiosities, Check-ins
                and Direction records are stored.
            clock: Tells the current time.
        """
        self._repositories = repositories
        self._clock = clock

    def for_conversation(
        self,
        snapshot: UserSnapshot,
        earlier: Sequence[DirectionRecord],
        upset: bool,
    ) -> ConversationJourneys:
        """Read the User's Journeys as they stand for the next reply.

        Args:
            snapshot: The User being answered.
            earlier: This Conversation's Direction records, oldest first.
            upset: Whether they are Overwhelmed or the Safeguard was set
                off, so no summary is owed now.

        Returns:
            Their Journeys, Formulations and names, the Journey owed its
            summary and whether a natural stop was reached.
        """
        journeys = self._repositories.journeys.list_for_user(snapshot.user.id)
        formulations = (
            formulations_by_id(self._repositories, snapshot.user.id) if journeys else {}
        )
        return ConversationJourneys(
            journeys=journeys,
            formulations=formulations,
            names=journey_names(journeys, formulations),
            owed_summary=(
                None if upset else summary_due_journey(journeys, formulations)
            ),
            natural_stop=reached_natural_stop(
                journeys, earlier, snapshot.settings.get(JOURNEY_DRIFT_LIMIT)
            ),
        )

    def list_for_director(
        self,
        snapshot: UserSnapshot,
        journeys: ConversationJourneys,
        current: DirectionRecord | None,
        first: WhatGoesFirst,
        now: datetime,
    ) -> list[ListedJourney]:
        """List the Journeys the Director may pick now, the Due Journey marked.

        The current Journey is the one the current Direction works on; a
        Journey held while they were upset counts as current and is due,
        even after a natural stop.

        Args:
            snapshot: The User being answered.
            journeys: Their Journeys as they stand.
            current: The Conversation's latest Direction record; None for
                none.
            first: What comes before the Due Journey in this reply.
            now: The current time.

        Returns:
            The Journeys code allows, numbered from 1, with the Due Journey
            marked, and marked overdue when it is.
        """
        return self._list_marked(
            snapshot,
            journeys.journeys,
            journeys.formulations,
            journeys.names,
            now,
            current_journey_id=ongoing_journey_id(current),
            natural_stop=journeys.natural_stop,
            first=first,
            held_journey_id=current.held_journey_id if current is not None else None,
        )

    def find_due(self, snapshot: UserSnapshot, now: datetime) -> DueJourney | None:
        """Find the User's Due Journey between Conversations, for a Check-in.

        Args:
            snapshot: The User.
            now: The current time.

        Returns:
            The Due Journey with its name and Formulation; None when no
            Journey is due.
        """
        journeys = self._repositories.journeys.list_for_user(snapshot.user.id)
        if not journeys:
            return None
        formulations = formulations_by_id(self._repositories, snapshot.user.id)
        names = journey_names(journeys, formulations)
        listed = self._list_marked(snapshot, journeys, formulations, names, now)
        due_id = marked_due_id(listed)
        journey = next((item for item in journeys if item.id == due_id), None)
        if journey is None:
            return None
        return DueJourney(
            journey=journey,
            name=journey_name(journey.stage, names.get(journey.id)),
            formulation=(
                formulations.get(journey.formulation_id)
                if journey.formulation_id is not None
                else None
            ),
        )

    def cap_reached(self, snapshot: UserSnapshot, now: datetime) -> bool:
        """Say whether Zeph has used up the Journeys it may start this week.

        Journeys Zeph started in chat count through their Journey asks; a Due
        Journey Check-in that starts one counts once it is sent, and through
        its Journey ask once a reply answers it.

        Args:
            snapshot: The User.
            now: The current time.

        Returns:
            True at or over the Admin-set weekly cap.
        """
        since = now - WEEK
        started_in_chat = zeph_asks_this_week(
            self._repositories.journeys.list_asks_since(snapshot.user.id, since), now
        )
        started_by_check_in = (
            self._repositories.check_ins.count_unanswered_journey_starts_since(
                snapshot.user.id, since
            )
        )
        return weekly_cap_reached(
            started_in_chat + started_by_check_in,
            limits_from(snapshot.settings).asks_per_week,
        )

    def count_due_conversations(self, user_id: UUID, conversation_id: UUID) -> None:
        """Keep each Journey's due count once a Conversation has ended.

        A Journey due in the Conversation and not worked on counts one more;
        one worked on or resting goes back to 0 (`next_due_count`). Only
        changed counts are saved.

        Args:
            user_id: The User whose Conversation it was.
            conversation_id: The ended Conversation.
        """
        records = self._repositories.directions.list_for_conversation(conversation_id)
        changed = {
            journey.id: count
            for journey in self._repositories.journeys.list_for_user(user_id)
            if (count := next_due_count(journey, records)) != journey.due_conversations
        }
        self._repositories.journeys.set_due_conversations(changed)

    def record_invitation(
        self,
        snapshot: UserSnapshot,
        conversation_id: UUID,
        journey: Journey,
        starts_now: bool,
    ) -> None:
        """Keep a reply on a Journey waiting for its stage invitation.

        The invitation is kept as a Journey ask on its first step, raised by
        Zeph and starting the Journey, so it counts toward the weekly cap and
        Journey judging judges the User's answer at Conversation end. When
        their latest message already said yes to starting now, the Journey
        starts: its first step moves to in progress.

        Args:
            snapshot: The User the reply went to.
            conversation_id: The Conversation it was sent in.
            journey: The Reflect or Act Journey, not started yet.
            starts_now: Whether the reply went straight into the first step.
        """
        step = next_step(journey)
        if step is None:
            return
        now = self._clock.now()
        self._repositories.journeys.record_ask(
            snapshot.user.id,
            ask_for(journey, step, conversation_id, now, JourneyAskRaiser.ZEPH),
        )
        if starts_now:
            self._repositories.journeys.save(accept_invitation(journey, now, None))

    def record_taken(
        self,
        snapshot: UserSnapshot,
        conversation_id: UUID,
        offered: OfferedStep,
        raised_by_user: bool,
    ) -> None:
        """Keep the step a reply took: the ask, the step in progress, a pause lifted.

        A step Zeph brought up because its agreed time had come is also kept
        as a Follow-up woven into the reply, so it isn't sent on its own and
        Check-ins don't ask it again. Both are saved only if the step's time
        is still the one read: if the scheduled job sent it meanwhile, that
        Follow-up stands and nothing more is saved.

        Args:
            snapshot: The User the reply went to.
            conversation_id: The Conversation it was sent in.
            offered: The step taken, on the terms it was taken.
            raised_by_user: Whether the User's own latest message raised it.
        """
        now = self._clock.now()
        self._repositories.journeys.record_ask(
            snapshot.user.id,
            ask_for(
                offered.journey,
                offered.step,
                conversation_id,
                now,
                raiser_for(offered, raised_by_user),
            ),
        )
        journey = start_step(offered.journey, offered.step.id, now)
        if raised_by_user:
            journey = apply_user_raised(journey, now)
        store = self._repositories.journeys
        if not is_woven_follow_up(offered, raised_by_user):
            store.save(journey)
            return
        follow_up = new_follow_up(
            offered.journey,
            offered.step,
            formulation_of(
                offered.journey,
                formulations_by_id(self._repositories, snapshot.user.id),
            ),
            now,
            conversation_id=conversation_id,
        )
        if offered.step.scheduled_at is not None:
            store.add_follow_up(follow_up, journey, offered.step.scheduled_at)

    def _list_marked(
        self,
        snapshot: UserSnapshot,
        journeys: Sequence[Journey],
        formulations: Mapping[UUID, Formulation],
        names: Mapping[UUID, str],
        now: datetime,
        current_journey_id: UUID | None = None,
        natural_stop: bool = False,
        first: WhatGoesFirst = NOTHING_FIRST,
        held_journey_id: UUID | None = None,
    ) -> list[ListedJourney]:
        """List the Journeys the Director may pick now, the Due Journey marked.

        Args:
            snapshot: The User.
            journeys: Their Journeys.
            formulations: Their Formulations, by ID.
            names: The Journeys' plain names, by ID.
            now: The current time.
            current_journey_id: The Journey the current Direction works on;
                None for Casual or no Conversation.
            natural_stop: Whether a Journey reached a natural stop in this
                Conversation, so none is due.
            first: What comes before the Due Journey.
            held_journey_id: The Held Journey, due even after a natural
                stop; None for none.

        Returns:
            The Journeys code allows, numbered from 1, with the Due Journey
            marked, and marked overdue when it is.
        """
        counts_by_id = count_evidence_by_formulation(
            self._repositories.formulations.list_assessed(snapshot.user.id)
        )
        listed = journeys_to_list(
            journeys,
            ListingFacts(names=names),
            snapshot.tier,
            now,
            self.cap_reached(snapshot, now),
            current_journey_id,
        )
        supporting = {
            journey.id: counts_for(
                formulations[journey.formulation_id], counts_by_id
            ).supporting
            for journey in journeys
            if journey.formulation_id is not None
            and journey.formulation_id in formulations
        }
        waiting_patterns = self._patterns_of_unstarted_journeys(
            snapshot, journeys, formulations
        )
        fade_after = snapshot.settings.get(PATTERN_FADE)
        due_id = due_journey(
            journeys,
            listed,
            DueFacts(
                supporting,
                limits_from(snapshot.settings).active_at_once,
                natural_stop,
                first.commitment or first.promised_topic,
                held_journey_id,
                faded_journey_ids=frozenset(
                    journey_id
                    for journey_id, pattern in waiting_patterns.items()
                    if shown_status(pattern, now, fade_after) == PatternStatus.FADED
                ),
                promised_journey_ids=self._promised_journey_ids(snapshot, journeys),
                lead_born_journey_ids=frozenset(
                    journey_id
                    for journey_id, pattern in waiting_patterns.items()
                    if pattern.from_lead
                ),
            ),
            now,
        )
        overdue = due_is_overdue(journeys, due_id)
        if first.lead and not overdue:
            return list(listed)
        return mark_due(listed, due_id, overdue)

    def _promised_journey_ids(
        self, snapshot: UserSnapshot, journeys: Sequence[Journey]
    ) -> frozenset[UUID]:
        """Find the not-started Journeys of a waiting Promised Topic.

        Args:
            snapshot: The User.
            journeys: Their Journeys.

        Returns:
            The Journeys, not started, whose Formulation a waiting Promised
            Topic whose time has come is about; the Curiosities are read
            only when a Formulation's Journey waits to start.
        """
        journey_by_formulation = {
            journey.formulation_id: journey.id
            for journey in journeys
            if not is_started(journey) and journey.formulation_id is not None
        }
        if not journey_by_formulation:
            return frozenset()
        promised = promised_topics_due(
            self._repositories.curiosities.list_waiting(snapshot.user.id),
            snapshot.local_now,
        )
        return frozenset(
            journey_by_formulation[curiosity.formulation_id]
            for curiosity in promised
            if curiosity.formulation_id in journey_by_formulation
        )

    def _patterns_of_unstarted_journeys(
        self,
        snapshot: UserSnapshot,
        journeys: Sequence[Journey],
        formulations: Mapping[UUID, Formulation],
    ) -> dict[UUID, Pattern]:
        """Find the Pattern behind each not-started Journey of a Formulation.

        Args:
            snapshot: The User.
            journeys: Their Journeys.
            formulations: Their Formulations, by ID.

        Returns:
            The Patterns, by Journey ID; the Patterns are read only when a
            Journey of a Pattern's Formulation waits to start.
        """
        pattern_by_journey = {
            journey.id: formulation.pattern_id
            for journey in journeys
            if not is_started(journey)
            and journey.formulation_id is not None
            and (formulation := formulations.get(journey.formulation_id)) is not None
            and formulation.pattern_id is not None
        }
        if not pattern_by_journey:
            return {}
        patterns = {
            pattern.id: pattern
            for pattern in self._repositories.patterns.list_for_user(snapshot.user.id)
        }
        return {
            journey_id: patterns[pattern_id]
            for journey_id, pattern_id in pattern_by_journey.items()
            if pattern_id in patterns
        }
