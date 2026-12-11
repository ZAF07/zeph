"""Rewriting a Formulation the User revised at Validate (ADR-0045, ADR-0050).

The Step Check mid-Conversation and Journey judging at Conversation end both
revise a Formulation this way, so a revised Validate moves the same way
whichever judged it.
"""

import logging

from companion.core.formulations import FormulationKeeper
from companion.core.journey_evidence import describe_evidence
from companion.core.models import (
    EvidenceContext,
    Formulation,
    FormulationChanges,
    Journey,
    UserSnapshot,
)
from companion.core.ports import Clock, Repositories
from companion.core.validate_rules import revised_in_place, revised_into_new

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
    ) -> None:
        """Rewrite a revised Formulation at once and move its Journey.

        The same knowledge rewrites it, its evidence is reassessed and its
        Journey goes back to Explore; other knowledge makes a new
        Formulation with its own Understand Journey, and the old one is Set
        aside as revised with its Journey ended. When the Formulation call
        gives nothing usable, nothing changes and Validate stays open, so a
        later check can try again.

        Args:
            snapshot: The User.
            journey: The Understand Journey.
            formulation: Its Formulation.
            quote: Their words saying what doesn't fit, found in their
                messages; kept on the rewritten Formulation.
            context: The quote's exchange and note.
        """
        revision = self._formulation_keeper.revise(
            snapshot,
            formulation,
            describe_evidence("What doesn't fit", quote, context),
        )
        if revision is None:
            logger.warning("A revised Formulation got no usable rewrite; left as is")
            return
        now = self._clock.now()
        with self._repositories.transaction() as transaction:
            repositories = transaction.repositories
            if revision.same_knowledge:
                reopened, revised = revised_in_place(
                    journey, revision.formulation, quote, now
                )
                repositories.formulations.save_changes(
                    FormulationChanges(updated=(revised,))
                )
                repositories.formulations.reassess_evidence(revision.evidence)
                repositories.formulations.update_statuses([revised])
                repositories.journeys.save(reopened)
                return
            into_new = revised_into_new(
                journey, formulation, revision.formulation, quote, now
            )
            repositories.formulations.save_changes(
                FormulationChanges(added=(into_new.new,), evidence=revision.evidence)
            )
            repositories.formulations.update_statuses([into_new.old])
            repositories.journeys.save(into_new.old_journey)
            repositories.journeys.save(into_new.new_journey)
