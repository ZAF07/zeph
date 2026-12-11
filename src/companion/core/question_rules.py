"""No two question-led replies in a row on a Journey (ADR-0050).

Plain rules with no I/O. A Stage Plan counts as a question-led reply when
its form says the reply asks a question, except for the asks that only
steer the Journey: Share's "want to hear what I've noticed?" and the drift
ask "carry on now or later?". A Reflect or Act invitation is on another
Journey, so it never counts against an Understand reply.
"""

from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from uuid import UUID

from companion.core.models import (
    JourneyStepName,
    StagePlan,
    StagePlanForm,
    StagePlanShape,
)
from companion.core.stage_planner import ASK_TO_GO_ON_AIM, moves_the_step

ONE_QUESTION_NOTE = (
    "Your last reply on this Journey asked a question, and this plan asks "
    "another. Never two question-led replies in a row: plan this reply to ask "
    "nothing. Take what they said and offer something back (a thought, a way "
    'of seeing it, what it might mean for them), and set "asks_question" false.'
)


def is_steering_ask(step: JourneyStepName, form: StagePlanForm) -> bool:
    """Say whether a plan only asks to steer the Journey.

    Args:
        step: The step planned for.
        form: The Stage Planner's form.

    Returns:
        True for Share's permission ask (at Share, before the reply that
        shares it) and for the drift ask; False otherwise.
    """
    share_permission = step == JourneyStepName.SHARE and not form.check_step_exit
    drift_ask = form.step_aim == ASK_TO_GO_ON_AIM
    return share_permission or drift_ask


def asks_a_counted_question(step: JourneyStepName, form: StagePlanForm) -> bool:
    """Say whether a plan asks a question the rule counts.

    Args:
        step: The step planned for.
        form: The Stage Planner's form.

    Returns:
        True when the reply asks a question that isn't a steering ask.
    """
    return form.asks_question and not is_steering_ask(step, form)


def counts_as_a_question(stage_plan: StagePlan) -> bool:
    """Say whether a saved Stage Plan was a question-led reply.

    Args:
        stage_plan: The saved plan.

    Returns:
        True when its reply asked a question the rule counts.
    """
    return asks_a_counted_question(stage_plan.step, stage_plan.form)


def breaks_the_question_rule(
    earlier: Sequence[StagePlan],
    journey_id: UUID,
    conversation_id: UUID,
    step: JourneyStepName,
    form: StagePlanForm,
) -> bool:
    """Say whether a new plan would make two question-led replies in a row.

    Args:
        earlier: Earlier Stage Plans, oldest first.
        journey_id: The Journey the new plan is for.
        conversation_id: The Conversation being replied in.
        step: The step the new plan is for.
        form: The new plan's form.

    Returns:
        True when the new plan asks a counted question and so did the
        latest plan for the same Journey in this Conversation.
    """
    if not asks_a_counted_question(step, form):
        return False
    previous = [
        stage_plan
        for stage_plan in earlier
        if stage_plan.journey_id == journey_id
        and stage_plan.conversation_id == conversation_id
    ]
    return bool(previous) and counts_as_a_question(previous[-1])


@dataclass(frozen=True)
class QuestionChecked:
    """A plan held to the question rule, and what happened.

    Attributes:
        form: The plan to use and save; "asks_question" is off when the
            reply was told to ask nothing.
        shape: Whether the plan asked, whether the planner was asked again
            and whether the reply was told to ask nothing, for the Model Call
            Log.
    """

    form: StagePlanForm
    shape: StagePlanShape


def hold_to_one_question(
    ask_planner: Callable[[str], StagePlanForm | None],
    description: str,
    form: StagePlanForm,
    breaks: Callable[[StagePlanForm], bool],
    must_move: bool,
) -> QuestionChecked:
    """Hold a plan to no two question-led replies in a row on its Journey.

    A plan that breaks the rule is asked for once more, with a note. A
    second answer that can't be read, holds back or doesn't move the step
    when it must is not used: the first plan stays. If the plan used still
    breaks the rule, the reply is told to ask nothing.

    Args:
        ask_planner: Makes the planner's call with a description and reads
            its form; None when the call failed or can't be read.
        description: What the planner was given.
        form: The plan it gave.
        breaks: Whether a plan breaks the rule (`breaks_the_question_rule`).
        must_move: Whether code holds the plan to moving the step.

    Returns:
        The plan to use, and the shape for the Model Call Log.
    """
    if not breaks(form):
        return QuestionChecked(
            form,
            StagePlanShape(
                asked_a_question=form.asks_question,
                asked_again=False,
                told_to_ask_nothing=False,
            ),
        )
    retried = ask_planner(f"{description}\n\n{ONE_QUESTION_NOTE}")
    usable = (
        retried
        if retried is not None
        and retried.not_now_reason is None
        and (not must_move or moves_the_step(retried))
        else form
    )
    still_breaks = breaks(usable)
    return QuestionChecked(
        replace(usable, asks_question=False) if still_breaks else usable,
        StagePlanShape(
            asked_a_question=usable.asks_question,
            asked_again=True,
            told_to_ask_nothing=still_breaks,
        ),
    )
