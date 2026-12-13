"""The Understand Stage Planner and Step Check Evals: each call alone on one moment.

An Understand Stage Planner case is a made-up Formulation whose Understand
Journey is at one step, and the recent messages. It is written the way the
reply path writes it for the planner, and the real planner call runs alone
on it. A Step Check case is a made-up Conversation on Share, Validate or a
Reflect step, ending with Zeph's reply just sent, written the way the Step
Check is given it. No Judge: code reads each answer as the reply path does
and checks it.
"""

import re
from collections.abc import Sequence
from datetime import datetime, timedelta
from uuid import UUID, uuid4

from companion.core.evals.cases import (
    DirectorCaseMessage,
    ReflectPlannerCase,
    StepCheckCase,
    UnderstandPlannerCase,
)
from companion.core.evals.models import CaseCheckResult, CaseOutcome, Check
from companion.core.evals.ports import EvalCompanion
from companion.core.evals.understanding_eval import transcript_line
from companion.core.journey_rules import (
    STEPS_BY_STAGE,
    new_journey,
    next_step,
    reach_step,
    step_of,
    understand_journey_for,
)
from companion.core.memory_retrieval import SavedMemory
from companion.core.models import (
    ConversationMessage,
    Formulation,
    FormulationStatus,
    Journey,
    JourneyStage,
    JourneyStepName,
    MessageDirection,
    MessageKind,
    MoodIntensity,
    Move,
    StagePlan,
    StagePlanForm,
    StepCheckResult,
    Understanding,
    UnderstandingForm,
    UserSnapshot,
)
from companion.core.recent_messages import RecentMessages
from companion.core.stage_planner import (
    describe_journey_list,
    moves_the_step,
    read_stage_plan_form,
)
from companion.core.step_check import describe_for_step_check
from companion.core.step_check_rules import (
    StepVerdict,
    evidence_for,
    read_step_verdict,
)
from companion.core.understand_planner import (
    describe_for_understand_planner,
    describe_formulation_for_stage,
)
from companion.core.understanding import newest_incoming_message_id

MESSAGE_GAP = timedelta(minutes=1)
UNREADABLE = "Its answer couldn't be read."
QUOTE_SEARCH_SIZE = 1
MOVES_THE_STEP = "moves"
NO_EITHER_OR = "Asks no either/or"
ASKED_EITHER_OR = re.compile(r"\bask\w*\b[^.?!]*\b(whether|if)\b[^.?!]*\bor\b")
QUESTION_WITH_OR = re.compile(r"[^.?!]*\bor\b[^.?!]*\?")


def asks_either_or(aim: str) -> bool:
    """Say whether a step aim asks an either/or question with two prepared answers.

    Args:
        aim: The plan's step aim.

    Returns:
        True when it asks whether or if one thing or another, or holds a
        question with "or" in it; False otherwise.
    """
    lowered = aim.lower()
    return bool(ASKED_EITHER_OR.search(lowered) or QUESTION_WITH_OR.search(lowered))


def earlier_plans(
    aims: Sequence[str], journey: Journey, conversation_id: UUID, now: datetime
) -> list[StagePlan]:
    """Make a case's earlier plans for its Journey, a minute apart.

    Args:
        aims: Their step aims, oldest first.
        journey: The Journey they were for, at its step.
        conversation_id: The made-up Conversation's ID.
        now: The case's time.

    Returns:
        The plans, oldest first, at the Journey's next step.
    """
    step = next_step(journey)
    assert step is not None
    count = len(aims)
    return [
        StagePlan(
            id=uuid4(),
            user_id=journey.user_id,
            journey_id=journey.id,
            conversation_id=conversation_id,
            message_id=None,
            step=step.step,
            form=StagePlanForm(step_aim=aim),
            made_at=now - MESSAGE_GAP * (count - number),
        )
        for number, aim in enumerate(aims)
    ]


def check_opening(expect_opening: str, form: StagePlanForm) -> Check:
    """Check whether a plan moves the step, or holds back for the reason expected.

    Args:
        expect_opening: "moves", or the "not now" reason expected.
        form: The form as the reply path reads it.

    Returns:
        The check.
    """
    given = form.not_now_reason.value if form.not_now_reason else "none"
    detail = f"lead_move {form.lead_move}, not_now_reason {given}: {form.step_aim}"
    if expect_opening == MOVES_THE_STEP:
        return Check(
            "Moves the step",
            form.not_now_reason is None and moves_the_step(form),
            detail,
        )
    return Check(f"Holds back: {expect_opening}", given == expect_opening, detail)


STARTS_NOW_CHECKS = {
    True: "Goes straight into the step",
    False: "Opens with the invitation",
}


def case_messages(
    messages: Sequence[DirectorCaseMessage], conversation_id: UUID, now: datetime
) -> list[ConversationMessage]:
    """Make a case's messages, a minute apart, the last a minute ago.

    Args:
        messages: The case's messages, in order.
        conversation_id: The made-up Conversation's ID.
        now: The case's time.

    Returns:
        The messages, oldest first.
    """
    count = len(messages)
    return [
        ConversationMessage(
            id=uuid4(),
            conversation_id=conversation_id,
            direction=(
                MessageDirection.INCOMING
                if message.from_person
                else MessageDirection.OUTGOING
            ),
            kind=MessageKind.TEXT,
            content=message.text,
            sent_at=now - MESSAGE_GAP * (count - number),
        )
        for number, message in enumerate(messages)
    ]


def case_formulation(
    hypothesis: str,
    plain_name: str,
    missing: Sequence[str],
    user_id: UUID,
    now: datetime,
) -> Formulation:
    """Make a case's Formulation, Hypothesised.

    Args:
        hypothesis: Its possible reason.
        plain_name: Its short plain name.
        missing: What is still missing about it.
        user_id: The made-up User's ID.
        now: The case's time.

    Returns:
        The Formulation.
    """
    return Formulation(
        id=uuid4(),
        user_id=user_id,
        pattern_id=uuid4(),
        observation_id=None,
        knowledge_version_id=uuid4(),
        hypothesis=hypothesis,
        reasoning="Each time, they put what the other person wanted first.",
        missing_evidence=tuple(missing),
        exploration_questions=(),
        status=FormulationStatus.HYPOTHESISED,
        created_at=now,
        updated_at=now,
        plain_name=plain_name,
    )


def journey_at(
    formulation: Formulation, step: JourneyStepName, now: datetime
) -> Journey:
    """Make the Formulation's Journey of the step's stage, at that step.

    Args:
        formulation: The Formulation.
        step: The step it is at: an Understand or Reflect step.
        now: The case's time.

    Returns:
        The Journey with every step before it reached, keeping no quote.
    """
    stage = next(stage for stage, steps in STEPS_BY_STAGE.items() if step in steps)
    journey = (
        understand_journey_for(formulation, now)
        if stage == JourneyStage.UNDERSTAND
        else new_journey(formulation.user_id, formulation.id, stage, now)
    )
    assert journey is not None
    for name in STEPS_BY_STAGE[stage]:
        if name == step:
            break
        journey = reach_step(journey, step_of(journey, name).id, now, None)
    return journey


def describe_planner_case(
    case: UnderstandPlannerCase,
    snapshot: UserSnapshot,
    moves: Sequence[Move],
    now: datetime,
) -> str:
    """Write the case as the reply path writes what the planner is given.

    The Understanding's means is the User's latest message, with no mood;
    there is no User Portrait, Life Thread or Knowledge. Earlier plans and
    the Director's reason are the case's own.

    Args:
        case: The case.
        snapshot: The made-up User, as the reply path reads them.
        moves: The Understand stage's Moves.
        now: The case's time.

    Returns:
        The planner's input.
    """
    conversation_id = uuid4()
    messages = case_messages(case.messages, conversation_id, now)
    formulation = case_formulation(
        case.hypothesis, case.plain_name, case.missing_evidence, snapshot.user.id, now
    )
    journey = journey_at(formulation, case.step, now)
    understanding = Understanding(
        id=uuid4(),
        user_id=snapshot.user.id,
        conversation_id=conversation_id,
        message_id=newest_incoming_message_id(messages),
        form=UnderstandingForm(
            mood="",
            intensity=MoodIntensity.LOW,
            cause_known=False,
            means=case.messages[-1].text,
        ),
        made_at=now,
    )
    return describe_for_understand_planner(
        snapshot,
        understanding,
        SavedMemory(
            categories=[], items=[], summaries=[], shared_photos=[], pickable=[]
        ),
        [],
        [],
        describe_journey_list([journey], {journey.id: case.plain_name}),
        journey,
        case.plain_name,
        describe_formulation_for_stage(formulation, case.supporting, 0),
        {},
        moves,
        earlier_plans(case.earlier_aims, journey, conversation_id, now),
        RecentMessages(conversation_id=conversation_id, messages=messages),
        director_reason=case.director_reason,
    )


def check_plan(
    case: UnderstandPlannerCase | ReflectPlannerCase, form: StagePlanForm | None
) -> list[Check]:
    """Check a Stage Planner's form against the case.

    Args:
        case: The Understand or Reflect Stage Planner case.
        form: The form as the reply path reads it; None when unreadable.

    Returns:
        For a Reflect case whether it flags the Step Check as expected (an
        Understand plan never does: the Journey check moves its state),
        then whether the step
        aim holds one of the words asked for and none it must not, then,
        for a Reflect or Act case that asks it, whether the plan goes
        straight into the step or opens with the invitation, and, for an
        Understand case that asks them, whether it moves the step or holds
        back for the reason expected and whether it asks no either/or.
    """
    flag_name = (
        "Flags the Step Check" if case.expect_check else "Doesn't flag the Step Check"
    )
    if form is None:
        return [Check(flag_name, False, UNREADABLE)]
    aim = form.step_aim
    flagged = "flagged" if form.check_step_exit else "not flagged"
    checks = (
        []
        if isinstance(case, UnderstandPlannerCase)
        else [
            Check(
                flag_name,
                form.check_step_exit == case.expect_check,
                f"{flagged}: {aim}",
            )
        ]
    )
    if case.aim_has_one_of:
        checks.append(
            Check(
                f"The aim holds one of: {', '.join(case.aim_has_one_of)}",
                any(words.lower() in aim.lower() for words in case.aim_has_one_of),
                aim,
            )
        )
    checks.extend(
        Check(f'The aim never holds "{words}"', words.lower() not in aim.lower(), aim)
        for words in case.aim_lacks
    )
    if isinstance(case, UnderstandPlannerCase) and case.expect_opening is not None:
        checks.append(check_opening(case.expect_opening, form))
    if isinstance(case, UnderstandPlannerCase) and case.expect_no_either_or:
        checks.append(Check(NO_EITHER_OR, not asks_either_or(aim), aim))
    if isinstance(case, ReflectPlannerCase) and case.expect_starts_now is not None:
        started = "starts_now true" if form.starts_now else "starts_now false"
        checks.append(
            Check(
                STARTS_NOW_CHECKS[case.expect_starts_now],
                form.starts_now == case.expect_starts_now,
                f"{started}: {aim}",
            )
        )
    return checks


def result_of(
    checks: Sequence[Check], messages: Sequence[DirectorCaseMessage], answer: str
) -> CaseCheckResult:
    """Turn checks into a case result, noting the messages and answer on a fail.

    Args:
        checks: The checks.
        messages: The case's messages.
        answer: The model's answer.

    Returns:
        A pass when every check passed.
    """
    passed = all(check.passed for check in checks)
    return CaseCheckResult(
        outcome=CaseOutcome.PASS if passed else CaseOutcome.FAIL,
        checks=list(checks),
        notes=(
            []
            if passed
            else [
                *(
                    transcript_line(message.from_person, message.text)
                    for message in messages
                ),
                f"It answered: {answer}",
            ]
        ),
    )


def check_understand_planner_case(
    case: UnderstandPlannerCase, companion: EvalCompanion
) -> CaseCheckResult:
    """Run the real Understand Stage Planner call on one moment and check its form.

    Args:
        case: The made-up moment and how the reply should be planned.
        companion: The app on the Eval database.

    Returns:
        The checks on the form. A failed case notes the recent messages and
        the planner's answer.
    """
    companion.connect_user()
    now = companion.now()
    answer, moves = companion.ask_understand_stage_planner(
        case.step,
        lambda snapshot, moves: describe_planner_case(case, snapshot, moves, now),
    )
    form = read_stage_plan_form(answer, {}, moves)
    return result_of(check_plan(case, form), case.messages, answer)


def describe_step_check_case(
    case: StepCheckCase,
    snapshot: UserSnapshot,
    messages: list[ConversationMessage],
    now: datetime,
) -> str:
    """Write the case as the Step Check is given it.

    Args:
        case: The case.
        snapshot: The made-up User, as the reply path reads them.
        messages: The case's messages, made.
        now: The case's time.

    Returns:
        The Step Check's input.
    """
    formulation = case_formulation(case.hypothesis, "", (), snapshot.user.id, now)
    return describe_for_step_check(
        snapshot,
        journey_at(formulation, case.step, now),
        case.step,
        formulation,
        messages,
    )


def check_verdict(
    case: StepCheckCase,
    verdict: StepVerdict | None,
    messages: Sequence[ConversationMessage],
) -> list[Check]:
    """Check the Step Check's verdict against the case.

    Args:
        case: The case.
        verdict: The verdict as the reply path reads it; None when
            unreadable or a result the step doesn't allow.
        messages: The case's messages, made.

    Returns:
        Whether it judged the expected result, then, for a result other
        than not reached, whether its quote is in the User's messages word
        for word.
    """
    name = f"Judges {case.expect.value.replace('_', ' ')}"
    if verdict is None:
        return [Check(name, False, UNREADABLE)]
    quote = f'"{verdict.quote}"' if verdict.quote else "no quote"
    judged = verdict.result.value.replace("_", " ")
    checks = [Check(name, verdict.result == case.expect, f"Judged {judged}: {quote}")]
    if case.expect != StepCheckResult.NOT_REACHED and verdict.result == case.expect:
        checks.append(
            Check(
                "Quotes their own words",
                evidence_for(verdict, messages, QUOTE_SEARCH_SIZE) is not None,
                quote,
            )
        )
    return checks


def check_step_check_case(
    case: StepCheckCase, companion: EvalCompanion
) -> CaseCheckResult:
    """Run the real Step Check call on one Conversation and check its verdict.

    Args:
        case: The made-up Conversation and the result expected.
        companion: The app on the Eval database.

    Returns:
        The checks on the verdict. A failed case notes the Conversation and
        the Step Check's answer.
    """
    companion.connect_user()
    now = companion.now()
    messages = case_messages(case.messages, uuid4(), now)
    answer = companion.ask_step_check(
        lambda snapshot: describe_step_check_case(case, snapshot, messages, now)
    )
    return result_of(
        check_verdict(case, read_step_verdict(answer, case.step), messages),
        case.messages,
        answer,
    )
