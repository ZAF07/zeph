"""Reflect steps: what each step's input reads (GRILL D16, D28).

Each Reflect step reads its own knowledge fields and its own part of the
User's memory:

| Step | Knowledge | From the User's memory |
|---|---|---|
| Meaning | the item's `applicability` | the Life Map |
| Origins | one `origins` route and its claim | its Life Thread, family |
| Costs and gains | the item's `mechanism` | what happened when they did it |
| Links | their other Formulations' items | their other Patterns |
| What I see now | a linked concept | the earlier steps' outcomes |

At every step a concept can come in as a lens: one linked `pairs_with` the
Formulation's item, or else the closest concept in meaning. Every field goes
through the one gating function, `format_knowledge_fields`.
"""

import logging
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from uuid import UUID

from companion.core.formulation_rules import is_recognised
from companion.core.journey_evidence import describe_evidence
from companion.core.journey_rules import STEP_NAMES, formulation_of
from companion.core.knowledge_retrieval import KnowledgeField, format_knowledge_fields
from companion.core.life_map import list_life_areas
from companion.core.models import (
    EvidenceStance,
    Formulation,
    Journey,
    JourneyStepName,
    JourneyStepStatus,
    KnowledgeEntry,
    KnowledgeLinkKind,
    KnowledgeOrigin,
    KnowledgeType,
    LifeArea,
    LifeThread,
    Observation,
    Pattern,
    Tier,
    UserSnapshot,
)
from companion.core.platform_settings import (
    JOURNEY_ORIGINS_CLOSENESS_PERCENT,
    KNOWLEDGE_CLOSENESS_PERCENT,
)
from companion.core.ports import Embedder, Repositories

logger = logging.getLogger(__name__)

STEP_FIELDS: Mapping[JourneyStepName, frozenset[KnowledgeField]] = {
    JourneyStepName.MEANING: frozenset(
        {KnowledgeField.DEFINITION, KnowledgeField.APPLICABILITY}
    ),
    JourneyStepName.ORIGINS: frozenset(
        {KnowledgeField.DEFINITION, KnowledgeField.ORIGINS, KnowledgeField.CLAIMS}
    ),
    JourneyStepName.COSTS_AND_GAINS: frozenset(
        {KnowledgeField.DEFINITION, KnowledgeField.MECHANISM}
    ),
    JourneyStepName.LINKS: frozenset({KnowledgeField.DEFINITION}),
    JourneyStepName.WHAT_I_SEE_NOW: frozenset(),
}
OTHER_ITEM_FIELDS = frozenset({KnowledgeField.DEFINITION})
LENS_FIELDS = frozenset(
    {
        KnowledgeField.DEFINITION,
        KnowledgeField.REFLECTION_QUESTIONS,
        KnowledgeField.MISREADINGS,
    }
)
EARLIER_STEPS = (
    JourneyStepName.MEANING,
    JourneyStepName.ORIGINS,
    JourneyStepName.COSTS_AND_GAINS,
    JourneyStepName.LINKS,
)
ORIGINS_GUIDANCE = (
    "High sensitivity: take it only when they seem calm, and drop it at the "
    "first sign they don't want to go there. Offer a route as a question "
    '("has it always felt like...?"), never as the cause.'
)
NO_ROUTE = (
    "No route fits what Zeph knows of their life: ask openly where it might "
    "have started, with no route."
)
WHAT_I_SEE_NOW_GUIDANCE = (
    "Help them say, in their own words, what they now see. Never say it for them."
)
LENS_HEADER = (
    "A way of seeing it that may fit, at this step or not at all: share it as "
    "a way of seeing, never preach; ask with its questions, never its "
    "misreadings:"
)


@dataclass(frozen=True)
class StepMemory:
    """What a Reflect step reads from the User's memory.

    Attributes:
        life_map_known: What Zeph knows of their life, one line per area
            (Meaning); "" for nothing.
        origin_thread: The Life Thread closest to the route offered
            (Origins); None for none.
        family_known: What Zeph knows of their family (Origins); "" for
            nothing.
        observations: What happened when they did it (Costs and gains).
        other_formulations: Their other recognised Formulations, each with
            its item's text (Links).
        other_patterns: Their other Patterns (Links).
    """

    life_map_known: str = ""
    origin_thread: LifeThread | None = None
    family_known: str = ""
    observations: tuple[Observation, ...] = ()
    other_formulations: tuple[tuple[Formulation, str], ...] = ()
    other_patterns: tuple[Pattern, ...] = ()


def pick_origin_route(
    closeness_by_route: Sequence[tuple[KnowledgeOrigin, float]], bar: float
) -> KnowledgeOrigin | None:
    """Pick the one route the Origins step offers.

    Args:
        closeness_by_route: Each route with how close it is in meaning to the
            User's closest Life Thread, from 0 to 1.
        bar: How close the route must be, from 0 to 1.

    Returns:
        The closest route at or over the bar (the first among equals); None
        when no route is that close.
    """
    best: tuple[KnowledgeOrigin, float] | None = None
    for route, closeness in closeness_by_route:
        if closeness >= bar and (best is None or closeness > best[1]):
            best = (route, closeness)
    return best[0] if best else None


def narrow_to_route(
    entry: KnowledgeEntry, route: KnowledgeOrigin | None
) -> KnowledgeEntry:
    """Keep only one route of an entry's origins, with the claim behind it.

    Args:
        entry: The Formulation's knowledge entry.
        route: The route offered; None for none.

    Returns:
        The entry with that route and the claims sharing its fact-check
        entry; with no route, no origins and no claims.
    """
    if route is None:
        return replace(entry, origins=(), claims=())
    return replace(
        entry,
        origins=(route,),
        claims=tuple(
            claim
            for claim in entry.claims
            if route.fact_check_id and claim.fact_check_id == route.fact_check_id
        ),
    )


def describe_outcomes(journey: Journey) -> str:
    """Write what the User said at the earlier Reflect steps.

    Args:
        journey: The Reflect Journey.

    Returns:
        Each earlier step reached with an outcome, in order, with the
        exchange around it and the note on what it shows; "" for none.
    """
    return "\n".join(
        describe_evidence(STEP_NAMES[step.step], step.outcome, step.outcome_context)
        for step in journey.steps
        if step.step in EARLIER_STEPS
        and step.status == JourneyStepStatus.REACHED
        and step.outcome
    )


def describe_observation(observation: Observation) -> str:
    """Write one thing the User did and what came of it.

    Args:
        observation: The Observation.

    Returns:
        E.g. '- When asked to stay late, they said yes; what came of it:
        missed the gym ("..." in their words)'.
    """
    parts = [
        f"when {observation.situation}" if observation.situation else "",
        observation.behaviour or observation.description,
        f"what came of it: {observation.outcome}" if observation.outcome else "",
    ]
    said = "; ".join(part for part in parts if part)
    return f'- {said} (they said: "{observation.source_excerpt}")'


def describe_memory(step: JourneyStepName, memory: StepMemory, outcomes: str) -> str:
    """Write the part of the User's memory a Reflect step reads.

    Args:
        step: The step.
        memory: What was read for it.
        outcomes: The earlier steps' outcomes, for What I see now.

    Returns:
        The memory lines with their headings; "" when there is nothing.
    """
    parts: list[str] = []
    if step == JourneyStepName.MEANING and memory.life_map_known:
        parts.append(
            f"What Zeph knows of their life, by area:\n{memory.life_map_known}"
        )
    if step == JourneyStepName.ORIGINS:
        if memory.origin_thread is not None:
            thread = memory.origin_thread
            parts.append(
                f"The part of their life the route is closest to: {thread.title}: "
                f"{thread.story}"
            )
        if memory.family_known:
            parts.append(f"What Zeph knows of their family: {memory.family_known}")
    if step == JourneyStepName.COSTS_AND_GAINS and memory.observations:
        parts.append(
            "What happened when they did it:\n"
            + "\n".join(describe_observation(item) for item in memory.observations)
        )
    if step == JourneyStepName.LINKS:
        if memory.other_formulations:
            parts.append(
                "Their other possible reasons they recognised:\n"
                + "\n".join(
                    f"- {formulation.hypothesis}\n{text}"
                    for formulation, text in memory.other_formulations
                )
            )
        if memory.other_patterns:
            parts.append(
                "Their other patterns:\n"
                + "\n".join(
                    f"- {pattern.name}: {pattern.description}"
                    for pattern in memory.other_patterns
                )
            )
    if step == JourneyStepName.WHAT_I_SEE_NOW and outcomes:
        parts.append(
            "What they said at the earlier steps, each with what it shows and "
            f"the exchange it was said in:\n{outcomes}"
        )
    return "\n".join(parts)


def describe_step_input(
    journey: Journey,
    step: JourneyStepName,
    entry: KnowledgeEntry | None,
    route: KnowledgeOrigin | None,
    lens: KnowledgeEntry | None,
    memory: StepMemory,
    tier: Tier,
) -> str:
    """Write what one Reflect step reads, below its line in the Casual Planner.

    Args:
        journey: The Journey.
        step: The step.
        entry: The Formulation's knowledge entry; None when it is no longer
            published.
        route: The route the Origins step offers; None for none.
        lens: The concept that may come in as a lens; None for none.
        memory: What was read from the User's memory for it.
        tier: The User's Tier.

    Returns:
        The step's guidance, its knowledge fields, the lens and its memory,
        each under a heading; "" when there is nothing.
    """
    parts: list[str] = []
    if step == JourneyStepName.ORIGINS:
        parts.append(ORIGINS_GUIDANCE)
        if route is None:
            parts.append(NO_ROUTE)
    if step == JourneyStepName.WHAT_I_SEE_NOW:
        parts.append(WHAT_I_SEE_NOW_GUIDANCE)
    fields = STEP_FIELDS[step]
    if entry is not None and fields:
        shown = (
            narrow_to_route(entry, route) if step == JourneyStepName.ORIGINS else entry
        )
        parts.append(
            "The knowledge it rests on:\n"
            + format_knowledge_fields(shown, tier, fields)
        )
    if lens is not None:
        parts.append(
            f"{LENS_HEADER}\n{format_knowledge_fields(lens, tier, LENS_FIELDS)}"
        )
    memory_text = describe_memory(step, memory, describe_outcomes(journey))
    if memory_text:
        parts.append(memory_text)
    return "\n".join(parts)


def has_other_recognised(journey: Journey, formulations: Sequence[Formulation]) -> bool:
    """Say whether the User recognised a Formulation other than a Journey's own.

    Args:
        journey: The Journey.
        formulations: The User's Formulations.

    Returns:
        True when they recognised another one.
    """
    return any(
        formulation.id != journey.formulation_id and is_recognised(formulation)
        for formulation in formulations
    )


def other_recognised(
    journey: Journey, formulations: Sequence[Formulation]
) -> list[Formulation]:
    """List the User's recognised Formulations other than a Journey's own.

    Args:
        journey: The Journey.
        formulations: The User's Formulations.

    Returns:
        The others they recognised, in the order given.
    """
    return [
        formulation
        for formulation in formulations
        if formulation.id != journey.formulation_id and is_recognised(formulation)
    ]


class ReflectStepReader:
    """Reads what a Reflect step's input needs: knowledge, a lens and memory."""

    def __init__(self, repositories: Repositories, embedder: Embedder) -> None:
        """Set up the reader.

        Args:
            repositories: Where knowledge and the User's memory are stored.
            embedder: Embeds routes and Formulations, to find the closest
                Life Thread and a concept by meaning.
        """
        self._repositories = repositories
        self._embedder = embedder

    def describe(
        self,
        snapshot: UserSnapshot,
        journey: Journey,
        step: JourneyStepName,
        formulations: Mapping[UUID, Formulation],
    ) -> str:
        """Write what one Reflect step reads.

        Args:
            snapshot: The User being answered.
            journey: The Journey.
            step: Its next step.
            formulations: The User's Formulations, by ID.

        Returns:
            The step's input below its line; "" when there is nothing.
        """
        formulation = formulation_of(journey, formulations)
        entry = self._entry(formulation)
        route, thread = (
            self._origin_route(snapshot, entry)
            if step == JourneyStepName.ORIGINS and entry is not None
            else (None, None)
        )
        return describe_step_input(
            journey,
            step,
            entry,
            route,
            self._lens(snapshot, formulation, entry),
            self._memory(snapshot, journey, step, formulation, formulations, thread),
            snapshot.tier,
        )

    def _entry(self, formulation: Formulation | None) -> KnowledgeEntry | None:
        """Read a Formulation's knowledge entry, if still published.

        Args:
            formulation: The Formulation; None for none.

        Returns:
            Its entry; None when there is none.
        """
        if formulation is None:
            return None
        entries = self._repositories.knowledge_base.published(
            [formulation.knowledge_version_id]
        )
        return entries[0] if entries else None

    def _origin_route(
        self, snapshot: UserSnapshot, entry: KnowledgeEntry
    ) -> tuple[KnowledgeOrigin | None, LifeThread | None]:
        """Pick the route closest to the User's Life Threads, and that Thread.

        Args:
            snapshot: The User being answered.
            entry: The Formulation's knowledge entry.

        Returns:
            The route and its closest Life Thread when one clears the bar;
            (None, None) otherwise, or when the search fails.
        """
        if not entry.origins:
            return None, None
        try:
            embeddings = self._embedder.embed_passages(
                [f"{route.route}: {route.looked_like}" for route in entry.origins]
            )
        except Exception:
            logger.exception("Could not embed the Origins routes; asking openly")
            return None, None
        closest: list[tuple[KnowledgeOrigin, float]] = []
        threads: dict[KnowledgeOrigin, LifeThread] = {}
        for route, embedding in zip(entry.origins, embeddings, strict=True):
            found = self._repositories.life_threads.closest_with_closeness(
                snapshot.user.id, embedding
            )
            if found is not None:
                threads[route] = found[0]
                closest.append((route, found[1]))
        picked = pick_origin_route(
            closest, snapshot.settings.get(JOURNEY_ORIGINS_CLOSENESS_PERCENT) / 100
        )
        return (picked, threads[picked]) if picked is not None else (None, None)

    def _lens(
        self,
        snapshot: UserSnapshot,
        formulation: Formulation | None,
        entry: KnowledgeEntry | None,
    ) -> KnowledgeEntry | None:
        """Find the concept that may come in as a lens.

        Args:
            snapshot: The User being answered.
            formulation: The Journey's Formulation; None for none.
            entry: Its knowledge entry; None for none.

        Returns:
            The first concept linked `pairs_with` the item; with none linked,
            the concept closest in meaning to the Formulation, at least as
            close as the knowledge bar; None when there is neither.
        """
        if formulation is None or entry is None:
            return None
        knowledge_base = self._repositories.knowledge_base
        linked = knowledge_base.linked_to(entry.slug, KnowledgeLinkKind.PAIRS_WITH)
        if linked:
            return linked[0]
        try:
            found = knowledge_base.closest_in_meaning(
                self._embedder.embed_query(f"{entry.name}: {formulation.hypothesis}"),
                min_closeness=snapshot.settings.get(KNOWLEDGE_CLOSENESS_PERCENT) / 100,
                limit=1,
                types={KnowledgeType.CONCEPT},
            )
        except Exception:
            logger.exception("Could not search for a lens concept; going without")
            return None
        return found[0] if found else None

    def _memory(
        self,
        snapshot: UserSnapshot,
        journey: Journey,
        step: JourneyStepName,
        formulation: Formulation | None,
        formulations: Mapping[UUID, Formulation],
        origin_thread: LifeThread | None,
    ) -> StepMemory:
        """Read the part of the User's memory a step needs.

        Args:
            snapshot: The User being answered.
            journey: The Journey.
            step: The step.
            formulation: The Journey's Formulation; None for none.
            formulations: The User's Formulations, by ID.
            origin_thread: The Life Thread closest to the route offered.

        Returns:
            What the step reads; empty for What I see now, whose outcomes
            are on the Journey.
        """
        user_id = snapshot.user.id
        repositories = self._repositories
        if step == JourneyStepName.MEANING:
            return StepMemory(life_map_known=self._life_map_known(user_id))
        if step == JourneyStepName.ORIGINS:
            return StepMemory(
                origin_thread=origin_thread,
                family_known=self._family_known(user_id),
            )
        if step == JourneyStepName.COSTS_AND_GAINS:
            if formulation is None or formulation.pattern_id is None:
                return StepMemory()
            return StepMemory(
                observations=tuple(
                    linked.observation
                    for linked in repositories.patterns.list_observations(user_id)
                    if linked.pattern_id == formulation.pattern_id
                    and linked.stance == EvidenceStance.SUPPORTS
                )
            )
        if step == JourneyStepName.LINKS:
            others = other_recognised(journey, list(formulations.values()))
            entries = {
                item.version_id: item
                for item in repositories.knowledge_base.published(
                    list(dict.fromkeys(other.knowledge_version_id for other in others))
                )
            }
            own_pattern = formulation.pattern_id if formulation else None
            return StepMemory(
                other_formulations=tuple(
                    (
                        other,
                        format_knowledge_fields(
                            entries[other.knowledge_version_id],
                            snapshot.tier,
                            OTHER_ITEM_FIELDS,
                        )
                        if other.knowledge_version_id in entries
                        else "",
                    )
                    for other in others
                ),
                other_patterns=tuple(
                    pattern
                    for pattern in repositories.patterns.list_for_user(user_id)
                    if pattern.id != own_pattern
                ),
            )
        return StepMemory()

    def _life_map_known(self, user_id: UUID) -> str:
        """Write what Zeph knows of the User's life, by area.

        Args:
            user_id: The User.

        Returns:
            One line per life area written so far; "" for none.
        """
        names = {
            details.area: details.name
            for details in list_life_areas(self._repositories)
        }
        return "\n".join(
            f"- {names.get(entry.area, entry.area.value)}: {entry.known}"
            for entry in self._repositories.life_map.list_for_user(user_id)
            if entry.known.strip()
        )

    def _family_known(self, user_id: UUID) -> str:
        """Write what Zeph knows of the User's family.

        Args:
            user_id: The User.

        Returns:
            The Life Map's family area; "" for nothing.
        """
        return next(
            (
                entry.known
                for entry in self._repositories.life_map.list_for_user(user_id)
                if entry.area == LifeArea.FAMILY and entry.known.strip()
            ),
            "",
        )
