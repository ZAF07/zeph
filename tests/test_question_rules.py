from dataclasses import replace
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

from companion.core.models import (
    JourneyStepName,
    StagePlan,
    StagePlanForm,
    StagePlanShape,
)
from companion.core.question_rules import (
    ONE_QUESTION_NOTE,
    breaks_the_question_rule,
    counts_as_a_question,
    hold_to_one_question,
)
from companion.core.stage_planner import ASK_TO_GO_ON_AIM

NOW = datetime(2026, 12, 11, 5, 7, tzinfo=UTC)
JOURNEY = uuid4()
CONVERSATION = uuid4()
ASKS = StagePlanForm(step_aim="Ask what accepting them changes.", asks_question=True)
OFFERS = StagePlanForm(step_aim="Say they can keep the wish.", asks_question=False)


def plan(
    form: StagePlanForm,
    step: JourneyStepName = JourneyStepName.EXPLORE_TOGETHER,
    journey_id: UUID = JOURNEY,
    conversation_id: UUID | None = CONVERSATION,
    minutes_ago: int = 1,
) -> StagePlan:
    """A saved Stage Plan, made some minutes ago."""
    return StagePlan(
        id=uuid4(),
        user_id=uuid4(),
        journey_id=journey_id,
        conversation_id=conversation_id,
        message_id=None,
        step=step,
        form=form,
        made_at=NOW - timedelta(minutes=minutes_ago),
    )


def breaks(earlier: list[StagePlan], form: StagePlanForm = ASKS) -> bool:
    """Whether a new Validate plan on the Journey breaks the rule."""
    return breaks_the_question_rule(
        earlier, JOURNEY, CONVERSATION, JourneyStepName.EXPLORE_TOGETHER, form
    )


def test_a_plan_that_asks_after_one_that_asked_breaks_the_rule() -> None:
    assert breaks([plan(ASKS)])


def test_a_plan_that_asks_after_one_that_did_not_is_fine() -> None:
    assert not breaks([plan(ASKS, minutes_ago=2), plan(OFFERS)])


def test_a_plan_that_does_not_ask_never_breaks_it() -> None:
    assert not breaks([plan(ASKS)], OFFERS)


def test_no_earlier_plan_never_breaks_it() -> None:
    assert not breaks([])


def test_shares_permission_ask_does_not_count() -> None:
    permission = StagePlanForm(
        step_aim="Ask whether they want to hear what Zeph noticed.",
        asks_question=True,
    )

    assert not counts_as_a_question(plan(permission, JourneyStepName.SHARE))
    assert not breaks([plan(permission, JourneyStepName.SHARE)])
    assert not breaks_the_question_rule(
        [plan(ASKS)], JOURNEY, CONVERSATION, JourneyStepName.SHARE, permission
    )


def test_the_share_reply_that_shares_it_counts() -> None:
    sharing = StagePlanForm(
        step_aim="Share it and ask where it rings true.",
        asks_question=True,
        shares_reason=True,
    )

    assert counts_as_a_question(plan(sharing, JourneyStepName.SHARE))


def test_the_drift_ask_does_not_count() -> None:
    drift_ask = StagePlanForm(step_aim=ASK_TO_GO_ON_AIM, asks_question=True)

    assert not counts_as_a_question(plan(drift_ask))
    assert not breaks([plan(drift_ask)])


def test_a_stage_invitation_on_another_journey_does_not_count() -> None:
    invitation = StagePlanForm(
        step_aim="Invite them to look at what it means.", asks_question=True
    )

    assert not breaks([plan(invitation, JourneyStepName.MEANING, uuid4())])


def test_a_question_on_another_journey_does_not_count() -> None:
    assert not breaks([plan(ASKS, journey_id=uuid4())])


def test_a_question_in_an_earlier_conversation_does_not_count() -> None:
    assert not breaks([plan(ASKS, conversation_id=uuid4())])
    assert not breaks([plan(ASKS, conversation_id=None)])


def test_only_the_latest_plan_on_the_journey_in_this_conversation_counts() -> None:
    assert breaks([plan(OFFERS, minutes_ago=3), plan(ASKS, minutes_ago=2)])
    assert not breaks(
        [plan(ASKS, minutes_ago=3), plan(OFFERS, minutes_ago=2)]
        + [plan(ASKS, journey_id=uuid4())]
    )


def asking_planner(*answers: StagePlanForm | None) -> tuple[list[str], Any]:
    """A planner that answers in turn, and the descriptions it was given."""
    given: list[str] = []
    queue = list(answers)

    def ask(description: str) -> StagePlanForm | None:
        given.append(description)
        return queue.pop(0)

    return given, ask


def test_a_plan_within_the_rule_is_kept_and_the_planner_not_asked_again() -> None:
    given, ask = asking_planner()

    checked = hold_to_one_question(ask, "input", ASKS, lambda form: False, True)

    assert given == []
    assert checked.form == ASKS
    assert checked.shape == StagePlanShape(True, False, False)


def test_a_second_question_asks_the_planner_once_more_with_a_note() -> None:
    offers = StagePlanForm(
        step_aim="Say they can keep the wish.", lead_move="Get curious"
    )
    given, ask = asking_planner(offers)

    checked = hold_to_one_question(
        ask, "input", ASKS, lambda form: form.asks_question, True
    )

    assert given == [f"input\n\n{ONE_QUESTION_NOTE}"]
    assert checked.form == offers
    assert checked.shape == StagePlanShape(False, True, False)


def test_still_asking_tells_the_reply_to_ask_nothing() -> None:
    still = StagePlanForm(
        step_aim="Ask again.", asks_question=True, lead_move="Get curious"
    )
    _, ask = asking_planner(still)

    checked = hold_to_one_question(
        ask, "input", ASKS, lambda form: form.asks_question, True
    )

    assert checked.form == replace(still, asks_question=False)
    assert checked.shape == StagePlanShape(True, True, True)


def test_an_unusable_second_answer_keeps_the_first_plan_asking_nothing() -> None:
    held_back = StagePlanForm(step_aim="Leave it.", lead_move=None)
    for second in (None, held_back):
        _, ask = asking_planner(second)

        checked = hold_to_one_question(
            ask, "input", ASKS, lambda form: form.asks_question, True
        )

        assert checked.form == replace(ASKS, asks_question=False)
        assert checked.shape == StagePlanShape(True, True, True)
