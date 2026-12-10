"""Act steps: what each step's input reads (GRILL D14, D17, D28).

Each Act step reads its own knowledge fields and its part of the Change Plan:

- Choose a change: no knowledge.
- Pick a practice: the candidate practices' `steps` and `dose`; the goal,
  the Reflection and the Origins outcome.
- Plan: the chosen practice's `dose`; the goal.
- Try and follow up: the chosen practice's `obstacles`; the plan and the
  tries so far.
- Review: the chosen practice's `signs_its_working`; the plan, the tries and
  an unsure Review.

Candidate practices are those linked `targets` the Formulation's item, or
else the closest practices in meaning (to the Formulation, or to the goal
when there is none), then up to `STAGE_EXTRAS_CAP` practices matched to the
Journey's quotes and the change goal (knowledge-steering D7). `not_when`
always passes through the one gating function, `format_knowledge_fields`,
and the model is told never to offer a practice whose `not_when` fits the
User's situation: code can't know that.
"""

import logging
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from uuid import UUID

from companion.core.journey_evidence import WITH_CONTEXT, describe_evidence
from companion.core.journey_rules import formulation_of
from companion.core.knowledge_retrieval import (
    KnowledgeField,
    format_knowledge_fields,
    fuse_rankings,
)
from companion.core.memory_retrieval import format_local_time
from companion.core.models import (
    ChangePlan,
    EvidenceContext,
    Formulation,
    Journey,
    JourneyStage,
    JourneyStepName,
    JourneyStepStatus,
    KnowledgeEntry,
    KnowledgeLinkKind,
    KnowledgeType,
    ReviewResult,
    Tier,
    UserSnapshot,
)
from companion.core.ports import Embedder, Repositories
from companion.core.stage_knowledge import (
    StageKnowledgeSearch,
    journey_quotes,
    stage_search_text,
)
from companion.core.timing import local_now

logger = logging.getLogger(__name__)

PRACTICES_SHOWN = 3
PRACTICE_TYPES = frozenset({KnowledgeType.PRACTICE})
PICK_FIELDS = frozenset(
    {KnowledgeField.DEFINITION, KnowledgeField.STEPS, KnowledgeField.DOSE}
)
CHOSEN_FIELDS: Mapping[JourneyStepName, frozenset[KnowledgeField]] = {
    JourneyStepName.PLAN: frozenset({KnowledgeField.DEFINITION, KnowledgeField.DOSE}),
    JourneyStepName.TRY_AND_FOLLOW_UP: frozenset(
        {KnowledgeField.DEFINITION, KnowledgeField.OBSTACLES}
    ),
    JourneyStepName.REVIEW: frozenset(
        {KnowledgeField.DEFINITION, KnowledgeField.SIGNS_ITS_WORKING}
    ),
}
CHOOSE_GUIDANCE = (
    "Help them say, in their own words, what they want to be different. Never "
    "set the goal for them."
)
PICK_GUIDANCE = (
    "Offer one or two of the practices below that fit, and let them choose. "
    'First read each one\'s "Not right when": never offer a practice whose '
    "situation fits theirs. Say why it fits what they found, in a few words "
    '("since..., this one..."), then its steps and how long and how often.'
)
NO_PRACTICE = (
    "No practice in the knowledge base fits yet: say so honestly, and help "
    "them find one small step of their own."
)
PLAN_GUIDANCE = (
    "Agree when and where they will do it and how often, and the days and "
    'times you will follow up on each try (e.g. "Thursday 7pm"). Keep to the '
    "practice's dose."
)
TRY_GUIDANCE = (
    "Ask how the try went. If it was hard, name the usual obstacle that fits "
    "and its way through, gently, never as a telling-off."
)
REVIEW_GUIDANCE = (
    "Ask, in your own words, whether it is working: is it becoming part of "
    "their life, does it need adjusting, or is it not working? Use the signs "
    "it's working as your guide, never as a checklist."
)
UNSURE_NOTE = (
    "Last time it wasn't clear how it's going: ask plainly, e.g. \"sounds "
    "like it's sticking, is it?\""
)


@dataclass(frozen=True)
class ReflectFindings:
    """What the User found in Reflect, which Pick a practice reads (D28).

    Attributes:
        reflection: What they said they now see; "" for none.
        reflection_context: The exchange around it and what it shows; None
            for none ("no context").
        origins: What they said at the Origins step; "" for none.
        origins_context: The exchange around it and what it shows; None for
            none ("no context").
    """

    reflection: str = ""
    reflection_context: EvidenceContext | None = None
    origins: str = ""
    origins_context: EvidenceContext | None = None


def describe_findings(findings: ReflectFindings) -> str:
    """Write what the User found in Reflect.

    Args:
        findings: What they found.

    Returns:
        Each thing they found, with the exchange it was said in and what it
        shows, under a heading; "" when they found nothing (e.g. an Act
        Journey with no Reflect behind it).
    """
    said = [
        describe_evidence(label, quote, context)
        for label, quote, context in (
            ("What they now see", findings.reflection, findings.reflection_context),
            (
                "Where they said it may have started",
                findings.origins,
                findings.origins_context,
            ),
        )
        if quote
    ]
    if not said:
        return ""
    return (
        "What they found when they reflected on it, in their words, "
        f"{WITH_CONTEXT}:\n" + "\n".join(said)
    )


def describe_plan(change_plan: ChangePlan, time_zone: str | None) -> str:
    """Write the plan agreed and the tries so far.

    Args:
        change_plan: The Change Plan.
        time_zone: The User's IANA time zone, for the Follow-up times.

    Returns:
        The plan and each try with the exchange it was told in, under
        headings; "" before a plan is agreed.
    """
    parts: list[str] = []
    plan = [
        f"when: {change_plan.plan_when}" if change_plan.plan_when else "",
        f"where: {change_plan.plan_where}" if change_plan.plan_where else "",
        f"how often: {change_plan.plan_how_often}"
        if change_plan.plan_how_often
        else "",
    ]
    agreed = "; ".join(part for part in plan if part)
    if agreed:
        parts.append(f"The plan they agreed: {agreed}")
    if change_plan.follow_up_times:
        parts.append(
            "Follow-up times agreed: "
            + ", ".join(
                format_local_time(local_now(time_zone, time))
                for time in sorted(change_plan.follow_up_times)
            )
        )
    if change_plan.tries:
        parts.append(
            f"How their tries went, in their words, {WITH_CONTEXT}:\n"
            + "\n".join(
                describe_evidence(
                    f"Try told {format_local_time(local_now(time_zone, item.at))}",
                    item.how_it_went,
                    item.context,
                )
                for item in change_plan.tries
            )
        )
    return "\n".join(parts)


def describe_goal(change_plan: ChangePlan) -> str:
    """Write a Change Plan's goal with the exchange it was said in.

    Args:
        change_plan: The Change Plan.

    Returns:
        The goal in their words with its note and exchange, or marked "no
        context" for a goal kept before context was.
    """
    return (
        f"Their goal, in their words, {WITH_CONTEXT}:\n"
        f"{describe_evidence('Goal', change_plan.goal, change_plan.goal_context)}"
    )


def describe_act_step_input(
    step: JourneyStepName,
    change_plan: ChangePlan | None,
    candidates: Sequence[KnowledgeEntry],
    chosen: KnowledgeEntry | None,
    findings: ReflectFindings,
    tier: Tier,
    time_zone: str | None,
) -> str:
    """Write what one Act step reads, below its line in the Casual Planner.

    Args:
        step: The step.
        change_plan: The Journey's Change Plan; None before the goal is set.
        candidates: The practices Pick a practice may offer.
        chosen: The practice they chose; None before they choose one.
        findings: What they found in Reflect, for Pick a practice.
        tier: The User's Tier.
        time_zone: The User's IANA time zone.

    Returns:
        The step's guidance, the goal, its knowledge fields and its part of
        the Change Plan, each under a heading.
    """
    if step == JourneyStepName.CHOOSE_A_CHANGE:
        return CHOOSE_GUIDANCE
    parts: list[str] = []
    if step == JourneyStepName.PICK_A_PRACTICE:
        parts.append(PICK_GUIDANCE)
    if change_plan is not None and change_plan.goal:
        parts.append(describe_goal(change_plan))
    if step == JourneyStepName.PICK_A_PRACTICE:
        found = describe_findings(findings)
        if found:
            parts.append(found)
        if candidates:
            parts.append(
                "Practices that may fit:\n"
                + "\n\n".join(
                    format_knowledge_fields(entry, tier, PICK_FIELDS)
                    for entry in candidates
                )
            )
        else:
            parts.append(NO_PRACTICE)
        return "\n".join(parts)
    guidance = {
        JourneyStepName.PLAN: PLAN_GUIDANCE,
        JourneyStepName.TRY_AND_FOLLOW_UP: TRY_GUIDANCE,
        JourneyStepName.REVIEW: REVIEW_GUIDANCE,
    }
    parts.insert(0, guidance[step])
    if step == JourneyStepName.REVIEW and (
        change_plan is not None and change_plan.review_result == ReviewResult.UNSURE
    ):
        parts.insert(1, UNSURE_NOTE)
    if chosen is not None:
        parts.append(
            "The practice they chose:\n"
            + format_knowledge_fields(chosen, tier, CHOSEN_FIELDS[step])
        )
    if change_plan is not None and step != JourneyStepName.PLAN:
        plan = describe_plan(change_plan, time_zone)
        if plan:
            parts.append(plan)
    return "\n".join(parts)


def not_working_practice(change_plan: ChangePlan | None) -> UUID | None:
    """Name the practice they found not working, so it isn't offered again.

    Args:
        change_plan: The Journey's Change Plan; None for none.

    Returns:
        The practice's version; None when none was found not working.
    """
    if change_plan is None or change_plan.review_result != ReviewResult.NOT_WORKING:
        return None
    return change_plan.practice_version_id


class ActStepReader:
    """Reads what an Act step's input needs: practices, the Change Plan, Reflect."""

    def __init__(self, repositories: Repositories, embedder: Embedder) -> None:
        """Set up the reader.

        Args:
            repositories: Where knowledge, Change Plans, Journeys and
                Reflections are stored.
            embedder: Embeds the Formulation or goal, to find practices by
                meaning.
        """
        self._repositories = repositories
        self._embedder = embedder
        self._knowledge_search = StageKnowledgeSearch(repositories, embedder)

    def describe(
        self,
        snapshot: UserSnapshot,
        journey: Journey,
        step: JourneyStepName,
        formulations: Mapping[UUID, Formulation],
        offered: Sequence[KnowledgeEntry],
    ) -> str:
        """Write what one Act step reads.

        Args:
            snapshot: The User being answered.
            journey: The Act Journey.
            step: Its next step.
            formulations: The User's Formulations, by ID.
            offered: The practices Pick a practice may offer
                (`practices_to_offer`), found once by the caller; read only
                at that step.

        Returns:
            The step's input below its line.
        """
        change_plan = self._repositories.change_plans.get_for_journey(journey.id)
        formulation = formulation_of(journey, formulations)
        picking = step == JourneyStepName.PICK_A_PRACTICE
        return describe_act_step_input(
            step,
            change_plan,
            offered if picking else (),
            self._chosen(change_plan),
            self._findings(snapshot.user.id, formulation)
            if picking
            else ReflectFindings(),
            snapshot.tier,
            snapshot.user.time_zone,
        )

    def practices_for(
        self,
        snapshot: UserSnapshot,
        journey: Journey,
        step: JourneyStepName,
        formulations: Mapping[UUID, Formulation],
    ) -> list[KnowledgeEntry]:
        """List the practices the Act Stage Planner thinks with at a step.

        Args:
            snapshot: The User being answered.
            journey: The Act Journey.
            step: Its next step.
            formulations: The User's Formulations, by ID.

        Returns:
            The step's own practices (at Pick a practice those it may offer,
            at a later step the one they chose if still published), then up
            to `STAGE_EXTRAS_CAP` practices matched to the Journey's quotes
            and the change goal; each once, a practice they found not
            working left out.
        """
        change_plan = self._repositories.change_plans.get_for_journey(journey.id)
        if step == JourneyStepName.PICK_A_PRACTICE:
            return self.practices_to_offer(
                snapshot, journey, formulation_of(journey, formulations), change_plan
            )
        chosen = self._chosen(change_plan)
        step_practices = (
            [chosen] if chosen is not None and step in CHOSEN_FIELDS else []
        )
        return self._with_matches(snapshot, journey, step_practices, change_plan)

    def practices_shown_at(
        self,
        snapshot: UserSnapshot,
        journey: Journey,
        step: JourneyStepName,
        formulation: Formulation | None,
        change_plan: ChangePlan | None,
    ) -> tuple[KnowledgeEntry, ...]:
        """List the practices a judged Act step was offered.

        Args:
            snapshot: The User whose step it is.
            journey: The Act Journey.
            step: The step judged.
            formulation: Its Formulation; None for none.
            change_plan: Its Change Plan; None for none.

        Returns:
            At Pick a practice the practices it may offer
            (`practices_to_offer`); none at any other step.
        """
        if step != JourneyStepName.PICK_A_PRACTICE:
            return ()
        return tuple(
            self.practices_to_offer(snapshot, journey, formulation, change_plan)
        )

    def practices_to_offer(
        self,
        snapshot: UserSnapshot,
        journey: Journey,
        formulation: Formulation | None,
        change_plan: ChangePlan | None,
    ) -> list[KnowledgeEntry]:
        """Find the practices Pick a practice may offer.

        The Act Stage Planner, the Step Check and Journey judging all read
        this list, so a practice offered is one they accept. It is matched to
        the Journey's quotes and goal, never the latest message, so it stays
        the same for the whole step.

        Args:
            snapshot: The User being answered.
            journey: The Act Journey.
            formulation: Its Formulation; None for none.
            change_plan: Its Change Plan; None for none.

        Returns:
            The linked (or closest) practices (`candidates`), then up to
            `STAGE_EXTRAS_CAP` matched ones; a practice found not working
            left out.
        """
        return self._with_matches(
            snapshot, journey, self.candidates(formulation, change_plan), change_plan
        )

    def _with_matches(
        self,
        snapshot: UserSnapshot,
        journey: Journey,
        step_practices: Sequence[KnowledgeEntry],
        change_plan: ChangePlan | None,
    ) -> list[KnowledgeEntry]:
        """Add the practices matched to the Journey's quotes and goal.

        When Knowledge doesn't work for the User nothing is matched and only
        the step's own practices are kept, as before.

        Args:
            snapshot: The User being answered.
            journey: The Act Journey.
            step_practices: The step's own practices, always kept.
            change_plan: Its Change Plan, for the goal; None for none.

        Returns:
            The step's own practices, then up to `STAGE_EXTRAS_CAP` matched
            ones; a practice found not working left out.
        """
        search_text = stage_search_text(
            journey_quotes(
                journey, self._repositories.journeys.list_for_user(snapshot.user.id)
            ),
            latest_message=(),
            change_goal=change_plan.goal if change_plan is not None else "",
        )
        with_matches = self._knowledge_search.candidates(
            snapshot, step_practices, search_text, PRACTICE_TYPES
        ) or list(step_practices)
        tried = not_working_practice(change_plan)
        return [entry for entry in with_matches if entry.version_id != tried]

    def candidates(
        self,
        formulation: Formulation | None,
        change_plan: ChangePlan | None,
    ) -> list[KnowledgeEntry]:
        """Find the practices Pick a practice may offer.

        Args:
            formulation: The Journey's Formulation; None for none.
            change_plan: The Journey's Change Plan; None for none.

        Returns:
            Up to `PRACTICES_SHOWN` practices linked `targets` the
            Formulation's item; with none linked, the practices closest to
            the Formulation, or to the goal when there is no Formulation, by
            meaning and by words. A practice they found not working is left
            out.
        """
        tried = not_working_practice(change_plan)
        entry = self._entry(formulation)
        knowledge_base = self._repositories.knowledge_base
        linked = (
            knowledge_base.linked_to(entry.slug, KnowledgeLinkKind.TARGETS)
            if entry is not None
            else []
        )
        found = [item for item in linked if item.version_id != tried]
        if not found:
            found = [
                item
                for item in self._closest_practices(formulation, entry, change_plan)
                if item.version_id != tried
            ]
        return found[:PRACTICES_SHOWN]

    def practices_about(self, about: str) -> list[KnowledgeEntry]:
        """Find the practices closest to what a User asked help with.

        Args:
            about: What they asked help with, in their words or a sentence.

        Returns:
            Up to `PRACTICES_SHOWN` practices, best first, by meaning and by
            words; none when there is nothing to search with.
        """
        return self._practices_closest_to(about)[:PRACTICES_SHOWN]

    def _closest_practices(
        self,
        formulation: Formulation | None,
        entry: KnowledgeEntry | None,
        change_plan: ChangePlan | None,
    ) -> list[KnowledgeEntry]:
        """Find the practices closest to the Formulation, or to the goal.

        Practices are matched by meaning and by the words they share with
        the text, and the two lists are merged (as the Formulation made at
        once is), so a goal in the User's everyday words still finds some;
        the model offers only those that fit.

        Args:
            formulation: The Journey's Formulation; None for none.
            entry: Its knowledge entry; None for none.
            change_plan: The Journey's Change Plan; None for none.

        Returns:
            The best practices, best first; none when there is nothing to
            search with or the search fails.
        """
        if formulation is not None:
            about = (
                f"{entry.name}: {formulation.hypothesis}"
                if entry
                else formulation.hypothesis
            )
        else:
            about = change_plan.goal if change_plan is not None else ""
        return self._practices_closest_to(about)

    def _practices_closest_to(self, about: str) -> list[KnowledgeEntry]:
        """Find the practices closest to a text, by meaning and by words.

        Args:
            about: The text to search with.

        Returns:
            The best practices, best first; none when the text is empty or
            the search fails.
        """
        if not about.strip():
            return []
        knowledge_base = self._repositories.knowledge_base
        limit = PRACTICES_SHOWN + 1
        try:
            return fuse_rankings(
                [
                    knowledge_base.closest_in_meaning(
                        self._embedder.embed_query(about),
                        min_closeness=0.0,
                        limit=limit,
                        types=PRACTICE_TYPES,
                    ),
                    knowledge_base.matching_words(
                        about, limit=limit, types=PRACTICE_TYPES
                    ),
                ],
                limit,
            )
        except Exception:
            logger.exception("Could not search for practices; offering none")
            return []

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

    def _chosen(self, change_plan: ChangePlan | None) -> KnowledgeEntry | None:
        """Read the practice the User chose, if still published.

        Args:
            change_plan: The Journey's Change Plan; None for none.

        Returns:
            The chosen practice's entry; None for none.
        """
        if change_plan is None or change_plan.practice_version_id is None:
            return None
        entries = self._repositories.knowledge_base.published(
            [change_plan.practice_version_id]
        )
        return entries[0] if entries else None

    def _findings(
        self, user_id: UUID, formulation: Formulation | None
    ) -> ReflectFindings:
        """Read what the User found in the Reflect Journey on the same Formulation.

        Args:
            user_id: The User.
            formulation: The Act Journey's Formulation; None for none.

        Returns:
            Their Reflection and Origins outcome, each with its context;
            empty when there is no Reflect Journey behind it.
        """
        if formulation is None:
            return ReflectFindings()
        reflect = next(
            (
                journey
                for journey in self._repositories.journeys.list_for_user(user_id)
                if journey.stage == JourneyStage.REFLECT
                and journey.formulation_id == formulation.id
            ),
            None,
        )
        if reflect is None:
            return ReflectFindings()
        reflection = next(
            (
                item.text
                for item in self._repositories.reflections.list_for_user(user_id)
                if item.journey_id == reflect.id
            ),
            "",
        )
        reached = {
            step.step: step
            for step in reflect.steps
            if step.status == JourneyStepStatus.REACHED
        }
        what_i_see_now_step = reached.get(JourneyStepName.WHAT_I_SEE_NOW)
        origins = reached.get(JourneyStepName.ORIGINS)
        return ReflectFindings(
            reflection=reflection,
            reflection_context=(
                what_i_see_now_step.outcome_context if what_i_see_now_step else None
            ),
            origins=(origins.outcome or "") if origins else "",
            origins_context=origins.outcome_context if origins else None,
        )
