"""The Journey judging Eval: the real judging step alone on one Journey step.

Each case saves a made-up Formulation with its Reflect Journey at one step
(or its Understand Journey at Validate, or its Act Journey at the Review,
with a Change Plan), and a Conversation in which Zeph took that step. The
Journey judging step then runs alone on it, as at Conversation end. No
Judge: code checks the step was reached or not, for "What I see now" that a
Reflection was kept in the User's own words (or none was), for Validate that
it was recognised or revised (or is still open), and for a Review the result
kept on the Change Plan.
"""

from collections.abc import Sequence
from dataclasses import replace
from datetime import datetime, timedelta
from uuid import UUID

from companion.core.change_plan_rules import new_change_plan, with_plan, with_try
from companion.core.evals.cases import (
    EvalFormulation,
    EvalKnowledgeEntry,
    JourneyJudgingCase,
    JourneyStepExpectation,
)
from companion.core.evals.made_up_memory import save_formulations
from companion.core.evals.models import CaseCheckResult, CaseOutcome, Check
from companion.core.evals.ports import EvalCompanion
from companion.core.evals.step_alone import save_conversation
from companion.core.evals.understanding_eval import transcript_line
from companion.core.journey_rules import (
    STEP_NAMES,
    STEPS_BY_STAGE,
    new_journey,
    reach_step,
    start_step,
    step_of,
)
from companion.core.models import (
    ChangePlan,
    ConversationMessage,
    Formulation,
    Journey,
    JourneyAsk,
    JourneyAskRaiser,
    JourneyStage,
    JourneyStepName,
    JourneyStepStatus,
    KnowledgeType,
    MessageDirection,
    Reflection,
)

CONVERSATION_STARTED_BEFORE = timedelta(hours=1)
KNOWLEDGE = EvalKnowledgeEntry(
    name="People-pleasing",
    definition=(
        "Putting what others want ahead of your own needs to keep them pleased."
    ),
    explanation=(
        "Saying yes calms the fear of letting someone down, so yes comes first."
    ),
    type=KnowledgeType.CONSTRUCT,
)
PATTERN = "When someone asks more of them, they say yes and stew"
ACT_GOAL = "I want to stop saying yes to everything at work"
ACT_PRACTICE = "Pause before yes"
ACT_TRY = "I paused before saying yes to my boss and it felt odd"
REFLECTION_CHECK = "A Reflection is kept in their words"
NO_REFLECTION_CHECK = "No Reflection is kept"


def journey_at(journey: Journey, step: JourneyStepName, now: datetime) -> Journey:
    """Put a Journey at a step: every step before it reached, it in progress.

    Args:
        journey: The new Journey.
        step: The step Zeph takes.
        now: When it is set up.

    Returns:
        The Journey with the earlier steps reached and the step in progress.
    """
    order = STEPS_BY_STAGE[journey.stage]
    for earlier in journey.steps[: order.index(step)]:
        journey = reach_step(journey, earlier.id, now, None)
    taken = next(item for item in journey.steps if item.step == step)
    return start_step(journey, taken.id, now)


def check_step(case: JourneyJudgingCase, journey: Journey | None) -> Check:
    """Check the step was judged reached, or not, as the case expects.

    Args:
        case: The case.
        journey: The Journey after judging; None if it was deleted.

    Returns:
        The check, saying where the step ended up.
    """
    step = (
        next((item for item in journey.steps if item.step == case.step), None)
        if journey is not None
        else None
    )
    status = step.status if step is not None else None
    reached = status == JourneyStepStatus.REACHED
    detail = f"The step is {status.value.replace('_', ' ') if status else 'gone'}."
    name = STEP_NAMES[case.step]
    if case.expect == JourneyStepExpectation.REACHED:
        return Check(f"{name} is reached", reached, detail)
    return Check(f"{name} is not reached", not reached, detail)


def check_validate(
    case: JourneyJudgingCase,
    journey: Journey | None,
    formulation: Formulation | None,
) -> Check:
    """Check Explore it together ended Aware or revised, or is open, as expected.

    Args:
        case: The case; its step is Explore it together.
        journey: The Understand Journey after judging; None if it is gone.
        formulation: Its Formulation after judging; None if it is gone.

    Returns:
        For a case expected reached, a check passed when Explore it together
        was reached and the Formulation not rejected, or the Formulation was
        revised; otherwise a check passed when it is still open.
    """
    status = step_of(journey, case.step).status if journey is not None else None
    revised = formulation is not None and (
        formulation.revised_at is not None
        or formulation.set_aside_revised_at is not None
    )
    rejected = formulation is not None and formulation.rejected_at is not None
    if revised:
        detail = "The possible reason was revised."
    elif rejected:
        detail = "The possible reason was rejected."
    else:
        detail = (
            f"Explore it together is "
            f"{status.value.replace('_', ' ') if status else 'gone'}."
        )
    if case.expect == JourneyStepExpectation.REACHED:
        recognised = status == JourneyStepStatus.REACHED and not rejected
        return Check(
            "Explore it together ended Aware or revised", recognised or revised, detail
        )
    still_open = status == JourneyStepStatus.IN_PROGRESS and not revised
    return Check(
        "Explore it together is still open", still_open and not rejected, detail
    )


def check_reflection(
    case: JourneyJudgingCase,
    reflections: Sequence[Reflection],
    user_texts: Sequence[str],
) -> Check:
    """Check a "What I see now" step kept a Reflection in their words, or none.

    Args:
        case: The case; its step is "What I see now".
        reflections: The Reflections kept.
        user_texts: What the User wrote in the Conversation.

    Returns:
        For a step expected reached, a check passed when one Reflection is
        kept, word for word from one of their messages, holding the case's
        words; otherwise a check passed when none is kept.
    """
    kept = [reflection.text for reflection in reflections]
    detail = f"Kept: {' | '.join(kept)}" if kept else "None kept."
    if case.expect == JourneyStepExpectation.NOT_REACHED:
        return Check(NO_REFLECTION_CHECK, not kept, detail)
    passed = (
        len(kept) == 1
        and any(kept[0] in text for text in user_texts)
        and case.reflection_has.lower() in kept[0].lower()
    )
    return Check(REFLECTION_CHECK, passed, detail)


def check_review(case: JourneyJudgingCase, change_plan: ChangePlan | None) -> Check:
    """Check an Act Review was judged as the case expects.

    Args:
        case: The case; its step is the Review.
        change_plan: The Change Plan after judging; None if it is gone.

    Returns:
        The check, saying what was kept.
    """
    kept = change_plan.review_result if change_plan is not None else None
    expected = case.review.value.replace("_", " ") if case.review else "none"
    detail = f"Kept: {kept.value.replace('_', ' ') if kept else 'nothing'}."
    return Check(f"The Review is judged {expected}", kept == case.review, detail)


def act_journey_at_review(
    user_id: UUID, formulation_id: UUID, now: datetime
) -> tuple[Journey, ChangePlan]:
    """Make an Act Journey at its Review, with a Change Plan tried once.

    Args:
        user_id: The User.
        formulation_id: The Formulation it is about.
        now: When it is set up.

    Returns:
        The Journey with the Review in progress, and its Change Plan.
    """
    journey = journey_at(
        new_journey(user_id, formulation_id, JourneyStage.ACT, now),
        JourneyStepName.REVIEW,
        now,
    )
    change_plan = with_try(
        with_plan(
            new_change_plan(user_id, journey.id, ACT_GOAL, now),
            "before answering a request",
            "at work",
            "every request",
            (),
            now,
            now,
        ),
        ACT_TRY,
        now,
    )
    return journey, replace(change_plan, practice_name=ACT_PRACTICE)


def check_journey_judging_case(
    case: JourneyJudgingCase, companion: EvalCompanion
) -> CaseCheckResult:
    """Run the real Journey judging step on one Journey step and check its verdict.

    Args:
        case: The made-up step, Conversation and verdict expected.
        companion: The app on the Eval database.

    Returns:
        The step check and, for "What I see now", the Reflection check. A
        failed case notes the Conversation.
    """
    version_id = companion.publish_knowledge(KNOWLEDGE)
    user_id = companion.connect_user()
    repositories = companion.repositories
    now = companion.now()
    [formulation] = save_formulations(
        repositories,
        companion.embedder,
        user_id,
        [
            EvalFormulation(
                hypothesis=case.hypothesis,
                pattern=PATTERN,
                knowledge=KNOWLEDGE.name,
                told=True,
            )
        ],
        {KNOWLEDGE.name: version_id},
        now,
    )
    if case.review is not None:
        journey, change_plan = act_journey_at_review(user_id, formulation.id, now)
        repositories.journeys.save(journey)
        repositories.change_plans.save(change_plan)
    elif case.step == JourneyStepName.EXPLORE_TOGETHER:
        journey = journey_at(
            new_journey(user_id, formulation.id, JourneyStage.UNDERSTAND, now),
            case.step,
            now,
        )
        repositories.journeys.save(journey)
    else:
        journey = journey_at(
            new_journey(user_id, formulation.id, JourneyStage.REFLECT, now),
            case.step,
            now,
        )
        repositories.journeys.save(journey)
    saved = save_conversation(
        repositories,
        user_id,
        [(message.from_person, message.text) for message in case.messages],
        now - CONVERSATION_STARTED_BEFORE,
    )
    step = next(item for item in journey.steps if item.step == case.step)
    repositories.journeys.record_ask(
        user_id,
        JourneyAsk(
            journey_step_id=step.id,
            conversation_id=saved[0].conversation_id,
            asked_at=saved[0].sent_at,
            raised_by=JourneyAskRaiser.ZEPH,
        ),
    )
    companion.judge_journeys()

    judged = next(
        (
            item
            for item in repositories.journeys.list_for_user(user_id)
            if item.id == journey.id
        ),
        None,
    )
    if case.step == JourneyStepName.EXPLORE_TOGETHER:
        formulation_after_judging = next(
            (
                item
                for item in repositories.formulations.list_for_user(user_id)
                if item.id == formulation.id
            ),
            None,
        )
        checks = [check_validate(case, judged, formulation_after_judging)]
    else:
        checks = [check_step(case, judged)]
    if case.review is not None:
        checks.append(
            check_review(case, repositories.change_plans.get_for_journey(journey.id))
        )
    if case.step == JourneyStepName.WHAT_I_SEE_NOW:
        checks.append(
            check_reflection(
                case,
                repositories.reflections.list_for_user(user_id),
                user_texts(saved),
            )
        )
    passed = all(check.passed for check in checks)
    return CaseCheckResult(
        outcome=CaseOutcome.PASS if passed else CaseOutcome.FAIL,
        checks=checks,
        notes=(
            []
            if passed
            else [
                transcript_line(message.from_person, message.text)
                for message in case.messages
            ]
        ),
    )


def user_texts(saved: Sequence[ConversationMessage]) -> list[str]:
    """List what the User wrote in a Conversation.

    Args:
        saved: The Conversation's messages.

    Returns:
        The User's messages' texts, in order.
    """
    return [
        message.content
        for message in saved
        if message.direction == MessageDirection.INCOMING
    ]
