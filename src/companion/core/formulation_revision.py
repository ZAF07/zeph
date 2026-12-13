"""Rewriting a Formulation the User revised in Explore it together (ADR-0051).

The Journey check before planning and Journey judging at Conversation end
both revise a Formulation this way, so a revise moves the same way whichever
judged it. The talk stays in Explore it together: no second Get context and
Share.
"""

import logging
from collections.abc import Sequence
from uuid import UUID

from companion.core.formulations import FormulationKeeper
from companion.core.journey_evidence import describe_evidence
from companion.core.models import (
    EvidenceContext,
    Formulation,
    FormulationChanges,
    FormulationEvidence,
    Journey,
    UserSnapshot,
)
from companion.core.ports import Clock, Repositories
from companion.core.understand_states import revised_in_place, revised_into_new
from companion.core.undo_log import UndoLog

logger = logging.getLogger(__name__)


class FormulationReviser:
    """Rewrites a revised Formulation at once and moves its Journey."""

    def __init__(
        self,
        repositories: Repositories,
        formulation_keeper: FormulationKeeper,
        clock: Clock,
    ) -> None:
        """Set up the reviser.

        Args:
            repositories: Where Formulations and Journeys are stored.
            formulation_keeper: Makes the Formulation call that rewrites it.
            clock: Tells the current time.
        """
        self._repositories = repositories
        self._formulation_keeper = formulation_keeper
        self._clock = clock

    def revise(
        self,
        snapshot: UserSnapshot,
        journey: Journey,
        formulation: Formulation,
        quote: str,
        context: EvidenceContext | None,
        undo_log: UndoLog,
    ) -> UUID | None:
        """Rewrite a revised Formulation at once and move its Journey.

        The same knowledge rewrites it, its evidence is reassessed and its
        Journey stays in Explore it together; other knowledge makes a new
        Formulation, already shared, with its own Understand Journey at
        Explore it together, and the old one is Set aside as revised with
        its Journey ended. When the Formulation call gives nothing usable,
        nothing changes, so a later check can try again.

        Args:
            snapshot: The User.
            journey: The Understand Journey.
            formulation: Its Formulation.
            quote: Their words saying what doesn't fit, found in their
                messages; kept on the rewritten Formulation.
            context: The quote's exchange and note.
            undo_log: Puts the Formulation, its evidence and its Journey back
                as they were, and deletes any new ones, if the reply is
                dropped.

        Returns:
            The Understand Journey the talk carries on in: the same one, or
            the new Formulation's; None when nothing changed.
        """
        revision = self._formulation_keeper.revise(
            snapshot,
            formulation,
            describe_evidence("What doesn't fit", quote, context),
        )
        if revision is None:
            logger.warning("A revised Formulation got no usable rewrite; left as is")
            return None
        now = self._clock.now()
        evidence_before = [
            link
            for link in self._repositories.formulations.list_evidence(snapshot.user.id)
            if link.formulation_id == formulation.id
        ]
        with self._repositories.transaction() as transaction:
            repositories = transaction.repositories
            if revision.same_knowledge:
                revised = revised_in_place(revision.formulation, quote, now)
                repositories.formulations.save_changes(
                    FormulationChanges(updated=(revised,))
                )
                repositories.formulations.reassess_evidence(revision.evidence)
                repositories.formulations.update_statuses([revised])
                undo_log.add(
                    lambda: self._put_back_in_place(formulation, evidence_before)
                )
                return journey.id
            into_new = revised_into_new(
                journey, formulation, revision.formulation, quote, now
            )
            repositories.formulations.save_changes(
                FormulationChanges(added=(into_new.new,), evidence=revision.evidence)
            )
            repositories.formulations.update_statuses([into_new.old])
            repositories.journeys.save(into_new.old_journey)
            repositories.journeys.save(into_new.new_journey)
        undo_log.add(
            lambda: self._put_back_from_new(
                formulation, journey, into_new.new.id, into_new.new_journey.id
            )
        )
        return into_new.new_journey.id

    def _put_back_in_place(
        self, formulation: Formulation, evidence: Sequence[FormulationEvidence]
    ) -> None:
        """Put a Formulation rewritten in place back as it was, with its evidence.

        Args:
            formulation: The Formulation as it was stored.
            evidence: Its evidence links as they were.
        """
        with self._repositories.transaction() as transaction:
            store = transaction.repositories.formulations
            store.save_changes(FormulationChanges(updated=(formulation,)))
            store.update_statuses([formulation])
            store.replace_evidence(formulation.id, evidence)

    def _put_back_from_new(
        self,
        formulation: Formulation,
        journey: Journey,
        new_formulation_id: UUID,
        new_journey_id: UUID,
    ) -> None:
        """Undo a revise into a new Formulation: delete it and its Journey.

        Args:
            formulation: The old Formulation as it was stored.
            journey: Its Understand Journey as it was stored.
            new_formulation_id: The new Formulation's ID.
            new_journey_id: The new Formulation's Journey's ID.
        """
        with self._repositories.transaction() as transaction:
            repositories = transaction.repositories
            repositories.journeys.delete(new_journey_id)
            repositories.formulations.delete(new_formulation_id)
            repositories.formulations.update_statuses([formulation])
            repositories.journeys.save(journey)
