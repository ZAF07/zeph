from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta
from typing import Any
from uuid import UUID

from companion.core.curiosity_purpose import keep_only_purposeful
from companion.core.formulation_read import is_whole_number
from companion.core.formulation_rules import (
    EvidenceCounts,
    FormulationLimits,
    apply_reaction,
    count_evidence_by_formulation,
    counts_for,
    limits_from,
    mark_shared,
    plan_statuses,
)
from companion.core.models import (
    Curiosity,
    CuriosityAim,
    CuriosityChanges,
    CuriosityState,
    Formulation,
    FormulationReaction,
    UserSnapshot,
)
from companion.core.platform_settings import CHECK_IN_REPLY_WINDOW
from companion.core.ports import Clock, Repositories

FORMULATION_AIMS = frozenset(
    {CuriosityAim.SHARE_FORMULATION, CuriosityAim.EXPLORE_FORMULATION}
)
REACTIONS_HEADER = (
    "Possible reasons Zeph brought up in this Conversation (Formulations), "
    "through a Curiosity, a Check-in or its Read. For each one they had a "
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


@dataclass(frozen=True)
class FormulationCuriosityContext:
    """What the Formulation Curiosities left from before are closed from.

    Attributes:
        now: The current time.
        formulation_curiosities: Every Curiosity of the User's that shares
            or explores a Formulation, whatever its state.
        reply_window: How long after a Check-in is sent a reply still
            answers it; a Check-in's Formulation Curiosity left unanswered
            longer was ignored.
    """

    now: datetime
    formulation_curiosities: Sequence[Curiosity]
    reply_window: timedelta


def was_ignored(curiosity: Curiosity, now: datetime, reply_window: timedelta) -> bool:
    """Say whether the User ignored a Check-in's Formulation Curiosity.

    Args:
        curiosity: A Formulation Curiosity.
        now: The current time.
        reply_window: How long a reply still answers a Check-in.

    Returns:
        True when a Check-in raised it, no Conversation answered it, and
        the reply window has passed.
    """
    return (
        curiosity.state == CuriosityState.RAISED
        and curiosity.raised_conversation_id is None
        and curiosity.raised_at is not None
        and curiosity.raised_at <= now - reply_window
    )


def is_awaiting_a_reply(
    curiosity: Curiosity, now: datetime, reply_window: timedelta
) -> bool:
    """Say whether a Check-in's Formulation Curiosity may still be answered.

    Args:
        curiosity: A Formulation Curiosity.
        now: The current time.
        reply_window: How long a reply still answers a Check-in.

    Returns:
        True when a Check-in raised it, no Conversation answered it yet,
        and the reply window hasn't passed.
    """
    return (
        curiosity.state == CuriosityState.RAISED
        and curiosity.raised_conversation_id is None
        and not was_ignored(curiosity, now, reply_window)
    )


def ignored_reactions(
    formulation_curiosities: Sequence[Curiosity],
    now: datetime,
    reply_window: timedelta,
) -> dict[UUID, FormulationReaction]:
    """Count each Formulation whose Check-in the User ignored as brushed off.

    Args:
        formulation_curiosities: The User's Formulation Curiosities.
        now: The current time.
        reply_window: How long a reply still answers a Check-in.

    Returns:
        A brush-off for each ignored one's Formulation, by Formulation ID.
    """
    return {
        curiosity.formulation_id: FormulationReaction.BRUSHED_OFF
        for curiosity in formulation_curiosities
        if curiosity.formulation_id is not None
        and was_ignored(curiosity, now, reply_window)
    }


def plan_formulation_curiosities(
    context: FormulationCuriosityContext,
) -> CuriosityChanges:
    """Close the Formulation Curiosities left from before.

    Share and Explore Curiosities are retired: the Understand Journey's
    steps do their job (ADR-0045), so none is written any more. A waiting
    one is closed; a raised one is closed once a Conversation answered it
    (its reaction is judged and recorded) or the User ignored its Check-in.

    Args:
        context: The User's Formulation Curiosities.

    Returns:
        No Curiosity to add; the waiting ones closed; and the raised ones
        closed.
    """
    closed_waiting: list[Curiosity] = []
    closed_raised: list[Curiosity] = []
    for curiosity in context.formulation_curiosities:
        if curiosity.state == CuriosityState.WAITING:
            closed_waiting.append(replace(curiosity, state=CuriosityState.CLOSED))
        elif curiosity.state == CuriosityState.RAISED and not is_awaiting_a_reply(
            curiosity, context.now, context.reply_window
        ):
            closed_raised.append(replace(curiosity, state=CuriosityState.CLOSED))
    return CuriosityChanges(
        added=[], updated=closed_waiting, reactions={}, judged=closed_raised
    )


def record_formulations_shared(
    repositories: Repositories,
    user_id: UUID,
    raised_ids: Collection[UUID],
    now: datetime,
) -> None:
    """Mark shared the Formulations whose Share Curiosity was just sent.

    Args:
        repositories: Where Curiosities and Formulations are stored.
        user_id: The User they were sent to.
        raised_ids: The Curiosities a reply or a Check-in just raised.
        now: When they were sent.
    """
    if not raised_ids:
        return
    shared_ids = {
        curiosity.formulation_id
        for curiosity in repositories.curiosities.list_formulation_curiosities(user_id)
        if curiosity.id in raised_ids
        and curiosity.aim == CuriosityAim.SHARE_FORMULATION
    }
    if not shared_ids:
        return
    changed = [
        shared
        for formulation in repositories.formulations.list_for_user(user_id)
        if formulation.id in shared_ids
        and (shared := mark_shared(formulation, now)) is not None
    ]
    if changed:
        repositories.formulations.update_statuses(changed)


def formulations_brought_up(
    formulations: Sequence[Formulation],
    raised_here: Sequence[Curiosity],
    said_in_reads: Collection[UUID],
    started_at: datetime | None = None,
) -> dict[int, Formulation]:
    """List the Formulations Zeph brought up in a Conversation, numbered.

    Args:
        formulations: All of the User's Formulations.
        raised_here: The Curiosities raised in the Conversation, a
            Check-in's included.
        said_in_reads: The Formulations its said Reads drew on, by ID.
        started_at: When the Conversation started; None to leave out those
            shared in it some other way.

    Returns:
        Those a raised Curiosity shares or explores, a said Read drew on,
        or that were shared since the Conversation started (one an Act Tier
        User asked for), by number from 1, the first written first; a
        rejected one is left out, since its reaction can't change. A
        Journey Curiosity that only targets a Formulation doesn't bring it
        up.
    """
    brought_up_ids = (
        {
            curiosity.formulation_id
            for curiosity in raised_here
            if curiosity.formulation_id is not None
            and curiosity.aim in FORMULATION_AIMS
        }
        | set(said_in_reads)
        | {
            formulation.id
            for formulation in formulations
            if started_at is not None
            and formulation.shared_at is not None
            and formulation.shared_at >= started_at
        }
    )
    brought_up = [
        formulation
        for formulation in formulations
        if formulation.id in brought_up_ids and formulation.rejected_at is None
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
    """Records how a User took their Formulations, then shares or explores the next.

    It runs in the Curiosity step at Conversation end (step 7 of the
    Formulations), after the keeping call judged the reactions.
    """

    def __init__(self, repositories: Repositories, clock: Clock) -> None:
        """Set up the follow-up.

        Args:
            repositories: Where Formulations, Patterns, Curiosities and the
                knowledge base are stored.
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
        """Record the reactions, then close the Formulation Curiosities done.

        A Check-in's Formulation Curiosity the User ignored counts as a
        brush-off of its Formulation.

        Args:
            snapshot: The User whose Conversation ended.
            users_formulations: Their Formulations, as read before the
                keeping call.
            reactions: How they took the Formulations brought up, by ID.
        """
        repositories = self._repositories
        user_id = snapshot.user.id
        now = self._clock.now()
        settings = snapshot.settings
        reply_window = settings.get(CHECK_IN_REPLY_WINDOW)
        limits = limits_from(settings)
        formulation_curiosities = repositories.curiosities.list_formulation_curiosities(
            user_id
        )
        if not users_formulations.formulations and not formulation_curiosities:
            return
        all_reactions = {
            **ignored_reactions(formulation_curiosities, now, reply_window),
            **reactions,
        }
        changed = plan_reactions(users_formulations, all_reactions, limits, now)
        if changed:
            repositories.formulations.update_statuses(changed)
        changes = plan_formulation_curiosities(
            FormulationCuriosityContext(
                now=now,
                formulation_curiosities=formulation_curiosities,
                reply_window=reply_window,
            )
        )
        changes = keep_only_purposeful(changes)
        if changes.added or changes.updated or changes.judged:
            repositories.curiosities.save_changes(changes)
