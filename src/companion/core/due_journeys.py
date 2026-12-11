"""Finds the User's Due Journey: the one Journey Zeph should start or carry on.

The Director is shown it in its Journey list at each reply, and a Check-in
may start or carry it on between Conversations. Both read it here, so the
rules in `direction_rules` (`journeys_to_list`, `due_journey`) are applied
the same way.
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
)
from companion.core.formulation_rules import (
    EvidenceCounts,
    count_evidence_by_formulation,
    counts_for,
    ready_to_share,
)
from companion.core.journey_rules import is_started
from companion.core.journey_rules import limits_from as journey_limits_from
from companion.core.journeys import (
    formulations_by_id,
    journey_cap_reached,
    journey_names,
)
from companion.core.models import (
    Formulation,
    Journey,
    JourneyStage,
    Pattern,
    PatternStatus,
    UserSnapshot,
)
from companion.core.patterns import shown_status
from companion.core.platform_settings import PATTERN_FADE
from companion.core.ports import Repositories
from companion.core.promised_topics import promised_topics_due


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


class DueJourneyFinder:
    """Lists the Journeys the Director may pick and marks the Due Journey."""

    def __init__(self, repositories: Repositories) -> None:
        """Set up the finder.

        Args:
            repositories: Where Journeys, their asks, Formulations,
                Observations and knowledge entries are stored.
        """
        self._repositories = repositories

    def list_marked(
        self,
        snapshot: UserSnapshot,
        journeys: Sequence[Journey],
        formulations: Mapping[UUID, Formulation],
        names: Mapping[UUID, str],
        now: datetime,
        current_journey_id: UUID | None = None,
        natural_stop: bool = False,
        commitment_first: bool = False,
        held_journey_id: UUID | None = None,
        promised_first: bool = False,
        lead_first: bool = False,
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
            commitment_first: Whether a commitment follow-up to ask by today
                goes first, so no Journey is due.
            held_journey_id: The Held Journey, due even after a natural
                stop; None for none.
            promised_first: Whether a Promised Topic is raised first, so
                no Journey is due.
            lead_first: Whether a Lead waits to be asked, so no Journey is
                due unless it is overdue.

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
                ready_ids=self._ready_ids(journeys, formulations, counts_by_id),
            ),
            snapshot.tier,
            now,
            journey_cap_reached(self._repositories, snapshot, now),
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
                journey_limits_from(snapshot.settings).active_at_once,
                natural_stop,
                commitment_first or promised_first,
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
        if lead_first and not overdue:
            return list(listed)
        return mark_due(listed, due_id, overdue)

    def find(self, snapshot: UserSnapshot, now: datetime) -> DueJourney | None:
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
        listed = self.list_marked(snapshot, journeys, formulations, names, now)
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

    def _ready_ids(
        self,
        journeys: Sequence[Journey],
        formulations: Mapping[UUID, Formulation],
        counts_by_id: Mapping[UUID, EvidenceCounts],
    ) -> set[UUID]:
        """Find the Understand Journeys whose Formulation is ready to share.

        Args:
            journeys: The User's Journeys.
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
