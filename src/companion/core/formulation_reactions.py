"""How a User took the Formulations Zeph shared in a Conversation, judged at its end."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import datetime
from typing import Any
from uuid import UUID

from companion.core.formulation_rules import (
    EvidenceCounts,
    FormulationLimits,
    apply_reaction,
    count_evidence_by_formulation,
    counts_for,
    limits_from,
    plan_statuses,
)
from companion.core.models import (
    Formulation,
    FormulationReaction,
    UserSnapshot,
)
from companion.core.ports import Clock, Repositories
from companion.core.understanding import is_whole_number

REACTIONS_HEADER = (
    "Possible reasons Zeph shared in this Conversation (Formulations). "
    "For each one they had a "
    "chance to answer, judge how they took it and add an entry to "
    '"curiosities": {"formulation": <its number>, "reaction": "recognised" | '
    '"rejected" | "unsure" | "brushed_off"}. recognised: they said it fits '
    "them; rejected: they said it isn't them; unsure: they weren't sure, or "
    "want to think about it; brushed_off: they ignored it, changed the "
    "subject or gave it a short non-answer:"
)

MADE_AT_ONCE_NOTE = (
    " (Made in this Conversation from their own words, because they asked to "
    "look at why. What they said before it was told describes what they do, "
    "not this reason: it is never a reaction. Judge only how they took this "
    "possible reason once it was told.)"
)


@dataclass(frozen=True)
class UsersFormulations:
    """A User's Formulations with their evidence, read once for one step.

    Attributes:
        formulations: All of the User's Formulations, the first written
            first.
        counts_by_id: Their evidence, added up, by Formulation ID.
    """

    formulations: Sequence[Formulation] = ()
    counts_by_id: Mapping[UUID, EvidenceCounts] = field(default_factory=dict)

    def with_changes(self, changed: Sequence[Formulation]) -> "UsersFormulations":
        """Give the Formulations with some of them changed.

        Args:
            changed: The Formulations as they are now stored.

        Returns:
            The same Formulations, each changed one replaced.
        """
        by_id = {formulation.id: formulation for formulation in changed}
        return replace(
            self,
            formulations=[
                by_id.get(formulation.id, formulation)
                for formulation in self.formulations
            ],
        )


def formulations_brought_up(
    formulations: Sequence[Formulation], started_at: datetime | None
) -> dict[int, Formulation]:
    """List the Formulations Zeph shared in a Conversation, numbered.

    Args:
        formulations: All of the User's Formulations.
        started_at: When the Conversation started; None for none shared.

    Returns:
        Those shared since the Conversation started (one an Act Tier User
        asked for), by number from 1, the first written first; a rejected
        one is left out, since its reaction can't change.
    """
    if started_at is None:
        return {}
    brought_up = [
        formulation
        for formulation in formulations
        if formulation.shared_at is not None
        and formulation.shared_at >= started_at
        and formulation.rejected_at is None
    ]
    return dict(enumerate(brought_up, start=1))


def describe_formulations_brought_up(
    brought_up: Mapping[int, Formulation], started_at: datetime | None = None
) -> str:
    """Write the Formulations brought up, for the Curiosity keeping model to judge.

    Args:
        brought_up: The Formulations, by number.
        started_at: When the Conversation started; one made at once since
            then is marked, so their own words before it was told aren't
            read as recognising it. None to mark none.

    Returns:
        The section with a blank line before it; "" when none was brought
        up.
    """
    if not brought_up:
        return ""
    lines = "\n".join(
        f"[{number}] {formulation.hypothesis}"
        + (
            MADE_AT_ONCE_NOTE
            if started_at is not None
            and formulation.observation_id is not None
            and formulation.created_at >= started_at
            else ""
        )
        for number, formulation in brought_up.items()
    )
    return f"\n\n{REACTIONS_HEADER}\n{lines}"


def read_formulation_reactions(
    entries: Sequence[Any], brought_up: Mapping[int, Formulation]
) -> dict[UUID, FormulationReaction]:
    """Read the reactions the keeping model judged for the Formulations brought up.

    Args:
        entries: The keeping model's entries.
        brought_up: The Formulations it was shown, by number.

    Returns:
        Each judged Formulation's reaction, by its ID; the first entry for
        a Formulation counts, and an unknown number or reaction is skipped.
    """
    known_reactions = {reaction.value for reaction in FormulationReaction}
    reactions: dict[UUID, FormulationReaction] = {}
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        number = entry.get("formulation")
        reaction = entry.get("reaction")
        formulation = brought_up.get(number) if is_whole_number(number) else None
        if (
            formulation is None
            or reaction not in known_reactions
            or formulation.id in reactions
        ):
            continue
        reactions[formulation.id] = FormulationReaction(reaction)
    return reactions


def plan_reactions(
    users_formulations: UsersFormulations,
    reactions: Mapping[UUID, FormulationReaction],
    limits: FormulationLimits,
    now: datetime,
) -> list[Formulation]:
    """Apply the User's reactions, then work out every status again.

    Args:
        users_formulations: The User's Formulations with their evidence.
        reactions: How they took the ones brought up, by Formulation ID.
        limits: The Admin-set limits.
        now: The current time.

    Returns:
        The Formulations that changed, as they should be stored.
    """
    counts_by_id = users_formulations.counts_by_id
    reacted = [
        apply_reaction(
            formulation,
            reactions[formulation.id],
            counts_for(formulation, counts_by_id),
            now,
        )
        if formulation.id in reactions
        else formulation
        for formulation in users_formulations.formulations
    ]
    changed = {
        formulation.id: formulation
        for formulation in reacted
        if formulation.id in reactions
    }
    for formulation in plan_statuses(reacted, counts_by_id, limits, now):
        changed[formulation.id] = formulation
    return list(changed.values())


class FormulationFollowUp:
    """Records how a User took the Formulations Zeph shared in a Conversation.

    It runs in the Curiosity step at Conversation end (step 7 of the
    Formulations), after the keeping call judged the reactions.
    """

    def __init__(self, repositories: Repositories, clock: Clock) -> None:
        """Set up the follow-up.

        Args:
            repositories: Where Formulations and their evidence are stored.
            clock: Tells the current time.
        """
        self._repositories = repositories
        self._clock = clock

    def load(self, user_id: UUID) -> UsersFormulations:
        """Read a User's Formulations with their evidence.

        Args:
            user_id: The User's ID.

        Returns:
            Their Formulations and evidence.
        """
        store = self._repositories.formulations
        return UsersFormulations(
            formulations=store.list_for_user(user_id),
            counts_by_id=count_evidence_by_formulation(store.list_assessed(user_id)),
        )

    def follow_up(
        self,
        snapshot: UserSnapshot,
        users_formulations: UsersFormulations,
        reactions: Mapping[UUID, FormulationReaction],
    ) -> None:
        """Record the reactions, then work out every status again.

        Args:
            snapshot: The User whose Conversation ended.
            users_formulations: Their Formulations, as read before the
                keeping call.
            reactions: How they took the Formulations brought up, by ID.
        """
        if not users_formulations.formulations:
            return
        changed = plan_reactions(
            users_formulations,
            reactions,
            limits_from(snapshot.settings),
            self._clock.now(),
        )
        if changed:
            self._repositories.formulations.update_statuses(changed)
