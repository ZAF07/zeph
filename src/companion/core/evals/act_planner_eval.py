"""The Act Stage Planner Eval: the planner call alone on one moment.

A case is a made-up Formulation the User recognised, whose Act Journey is at
one step, and the recent messages. It is written the way the reply path
writes it for the planner, and the real planner call runs alone on it. No
Judge: code reads the answer as the reply path does and checks it.
"""

from collections.abc import Sequence
from datetime import datetime
from uuid import uuid4

from companion.core.act_planner import (
    describe_for_act_planner,
    describe_practices,
    describe_shared_base,
)
from companion.core.evals.cases import ActPlannerCase
from companion.core.evals.models import CaseCheckResult
from companion.core.evals.ports import EvalCompanion
from companion.core.evals.understand_planner_eval import (
    case_formulation,
    case_messages,
    check_plan,
    journey_at,
    result_of,
)
from companion.core.memory_retrieval import SavedMemory
from companion.core.models import (
    MoodIntensity,
    Move,
    Understanding,
    UnderstandingForm,
    UserSnapshot,
)
from companion.core.recent_messages import RecentMessages
from companion.core.stage_planner import (
    describe_invitation,
    describe_journey_list,
    read_stage_plan_form,
)
from companion.core.understanding import newest_incoming_message_id

NO_STEP_READING = "No Change Plan yet."


def describe_act_planner_case(
    case: ActPlannerCase,
    snapshot: UserSnapshot,
    moves: Sequence[Move],
    now: datetime,
) -> str:
    """Write the case as the reply path writes what the planner is given.

    The Understanding's means is the User's latest message, with no mood;
    the Journey counts as started, with no agreed time, unless the case
    says it isn't started yet: then the planner is told to open with its
    stage invitation. There is no User Portrait, Life Thread, Gap note,
    Change Plan, practice or earlier plan.

    Args:
        case: The case.
        snapshot: The made-up User, as the reply path reads them.
        moves: The Act stage's Moves.
        now: The case's time.

    Returns:
        The planner's input.
    """
    conversation_id = uuid4()
    messages = case_messages(case.messages, conversation_id, now)
    formulation = case_formulation(
        case.hypothesis, case.plain_name, (), snapshot.user.id, now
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
    return describe_for_act_planner(
        snapshot,
        describe_shared_base(
            snapshot,
            understanding,
            SavedMemory(
                categories=[], items=[], summaries=[], shared_photos=[], pickable=[]
            ),
            [],
            [],
            describe_journey_list([journey], {journey.id: case.plain_name}),
        ),
        journey,
        case.plain_name,
        describe_invitation(journey, snapshot) if case.not_started else "",
        formulation,
        NO_STEP_READING,
        "",
        describe_practices({}, moves, snapshot.tier),
        [],
        RecentMessages(conversation_id=conversation_id, messages=messages),
    )


def check_act_planner_case(
    case: ActPlannerCase, companion: EvalCompanion
) -> CaseCheckResult:
    """Run the real Act Stage Planner call on one moment and check its form.

    Args:
        case: The made-up moment and how the reply should be planned.
        companion: The app on the Eval database.

    Returns:
        The checks on the form. A failed case notes the recent messages and
        the planner's answer.
    """
    companion.connect_user()
    now = companion.now()
    answer, moves = companion.ask_act_stage_planner(
        lambda snapshot, moves: describe_act_planner_case(case, snapshot, moves, now)
    )
    form = read_stage_plan_form(answer, {}, moves)
    return result_of(check_plan(case, form), case.messages, answer)
