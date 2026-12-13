"""A Stage Planner acts at an Opening, or holds back with a valid reason (issue 22)."""

from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from uuid import uuid4

from companion.core.direction_rules import HELD_NOTE, held_back_record
from companion.core.evals.understand_planner_eval import check_opening
from companion.core.journey_rules import OfferedStep, new_journey, start_step
from companion.core.models import (
    Direction,
    DirectionRecord,
    JourneyStage,
    Move,
    NotNowReason,
    StagePlanForm,
)
from companion.core.stage_planner import (
    DIRECTOR_REASON_LINE,
    HELD_BACK_WITHOUT_VALID_REASON,
    HeldBack,
    must_move_the_step,
    plan_or_hold_back,
    read_not_now_reason,
)
from tests.fakes import director_answer, stage_plan_answer
from tests.test_act_steps import acting, at_act_step, take_act_step
from tests.test_curiosity_pace_in_replies import send
from tests.test_journeys import World, rows, take_step
from tests.test_reflect_steps import ready
from tests.test_understand_stage_planner import (
    at_explore_together,
    latest_turn,
    planner_sees,
    say,
    world,
)

__all__ = ["world"]

NOW = datetime(2026, 12, 11, 2, 0, tzinfo=UTC)
OPENING_REASON = "For sure man: a calm Opening, carry the Due Journey on."
HOLDING_AIM = "Close the Turkey thread warmly and ask nothing."
MOVING_AIM = "By the way, still curious: when did it last happen with a friend?"
GET_CURIOUS = Move(
    id=uuid4(),
    name="Get curious",
    when_it_fits="",
    how_to_do_it="",
    sort_order=1,
    needed_feature=None,
)


def scripted(
    *forms: StagePlanForm | None,
) -> tuple[list[str], Callable[[str], StagePlanForm | None]]:
    """A planner call that answers the forms in order and keeps what it was given."""
    given: list[str] = []
    answers = list(forms)

    def ask(description: str) -> StagePlanForm | None:
        given.append(description)
        return answers.pop(0)

    return given, ask


def test_a_moving_plan_is_used_as_is_with_one_call() -> None:
    moving = StagePlanForm(step_aim=MOVING_AIM, lead_move="Get curious")
    given, ask = scripted(moving)

    assert plan_or_hold_back(ask, "plan it", uuid4(), True, overwhelmed=False) == moving
    assert given == ["plan it"]


def test_a_valid_not_now_holds_the_journey_back() -> None:
    journey_id = uuid4()
    given, ask = scripted(
        StagePlanForm(step_aim=HOLDING_AIM, not_now_reason=NotNowReason.ASKED_TO_STOP)
    )

    held = plan_or_hold_back(ask, "plan it", journey_id, True, overwhelmed=False)

    assert held == HeldBack(journey_id, NotNowReason.ASKED_TO_STOP)
    assert len(given) == 1


def test_a_hold_back_with_no_reason_is_asked_once_more_and_a_move_is_used() -> None:
    moving = StagePlanForm(step_aim=MOVING_AIM, lead_move="Get curious")
    given, ask = scripted(StagePlanForm(step_aim=HOLDING_AIM), moving)

    assert plan_or_hold_back(ask, "plan it", uuid4(), True, overwhelmed=False) == moving
    assert given[1].startswith("plan it\n\n")
    assert HOLDING_AIM in given[1]
    assert "asked_to_stop, urgent_new_topic or overwhelmed" in given[1]


def test_overwhelmed_is_a_valid_hold_back_while_the_understanding_says_so() -> None:
    journey_id = uuid4()
    given, ask = scripted(
        StagePlanForm(step_aim=HOLDING_AIM, not_now_reason=NotNowReason.OVERWHELMED)
    )

    held = plan_or_hold_back(ask, "plan it", journey_id, True, overwhelmed=True)

    assert held == HeldBack(journey_id, NotNowReason.OVERWHELMED)
    assert len(given) == 1


def test_overwhelmed_when_the_understanding_says_otherwise_is_asked_once_more() -> None:
    moving = StagePlanForm(step_aim=MOVING_AIM, lead_move="Get curious")
    given, ask = scripted(
        StagePlanForm(step_aim=HOLDING_AIM, not_now_reason=NotNowReason.OVERWHELMED),
        moving,
    )

    assert plan_or_hold_back(ask, "plan it", uuid4(), True, overwhelmed=False) == (
        moving
    )
    assert HOLDING_AIM in given[1]


def test_overwhelmed_twice_when_they_are_not_counts_as_no_valid_reason() -> None:
    journey_id = uuid4()
    overwhelmed_hold = StagePlanForm(
        step_aim=HOLDING_AIM, not_now_reason=NotNowReason.OVERWHELMED
    )
    _, ask = scripted(overwhelmed_hold, overwhelmed_hold)

    held = plan_or_hold_back(ask, "plan it", journey_id, True, overwhelmed=False)

    assert held == HeldBack(journey_id, None)


def test_overwhelmed_is_read_as_a_reason() -> None:
    assert read_not_now_reason(" Overwhelmed ") == NotNowReason.OVERWHELMED


def test_holding_back_twice_with_no_reason_holds_it_back_without_one() -> None:
    journey_id = uuid4()
    _, ask = scripted(StagePlanForm(step_aim=HOLDING_AIM), None)

    held = plan_or_hold_back(ask, "plan it", journey_id, True, overwhelmed=False)

    assert held == HeldBack(journey_id, None)


def test_a_failed_first_call_is_left_to_the_fallback_aim() -> None:
    given, ask = scripted(None)

    assert plan_or_hold_back(ask, "plan it", uuid4(), True, overwhelmed=False) is None
    assert len(given) == 1


def test_a_plan_is_not_held_to_moving_when_it_may_not_take_the_step() -> None:
    holding = StagePlanForm(step_aim=HOLDING_AIM)
    _, ask = scripted(holding)

    assert (
        plan_or_hold_back(ask, "plan it", uuid4(), False, overwhelmed=False) == holding
    )


def test_only_offered_moves_and_a_step_open_now_hold_a_plan_to_moving() -> None:
    """Moves offered and a started Journey whose step may be taken now."""

    def terms(**fields: object) -> OfferedStep:
        """Step terms with the given fields set."""
        return OfferedStep(
            journey=None,
            step=None,
            only_if_they_raise=bool(fields.get("only_if_they_raise")),
            follow_up_due=False,
            upcoming_at=fields.get("upcoming_at"),
        )

    waiting = new_journey(uuid4(), uuid4(), JourneyStage.REFLECT, NOW)
    started = start_step(waiting, waiting.steps[0].id, NOW)

    assert must_move_the_step([GET_CURIOUS], started)
    assert must_move_the_step([GET_CURIOUS], started, terms())
    assert not must_move_the_step([], started)
    assert not must_move_the_step([GET_CURIOUS], waiting)
    assert not must_move_the_step(
        [GET_CURIOUS], started, terms(only_if_they_raise=True)
    )
    assert not must_move_the_step([GET_CURIOUS], started, terms(upcoming_at=NOW))


def test_only_reasons_on_the_fixed_list_are_read() -> None:
    assert read_not_now_reason("asked_to_stop") == NotNowReason.ASKED_TO_STOP
    assert read_not_now_reason(" Urgent_New_Topic ") == NotNowReason.URGENT_NEW_TOPIC
    assert read_not_now_reason("light_mood") is None
    assert read_not_now_reason("late_at_night") is None
    assert read_not_now_reason(None) is None


def direction_record(**fields: object) -> DirectionRecord:
    """A Direction record on an Understand Journey, with fields changed."""
    values: dict[str, object] = {
        "id": uuid4(),
        "user_id": uuid4(),
        "conversation_id": uuid4(),
        "message_id": uuid4(),
        "direction": Direction.UNDERSTAND,
        "journey_id": uuid4(),
        "reason": OPENING_REASON,
        "turns_held": 3,
        "drift_count": 1,
        "asked_director": True,
        "made_at": NOW,
        "due_journey_id": uuid4(),
        **fields,
    }
    return DirectionRecord(**values)


def test_a_held_back_record_turns_casual_holding_the_journey() -> None:
    record = direction_record()
    previous = direction_record(direction=Direction.CASUAL, journey_id=None)

    held = held_back_record(record, previous, NotNowReason.URGENT_NEW_TOPIC)

    assert held.direction == Direction.CASUAL
    assert held.journey_id is None
    assert held.held_journey_id == record.journey_id
    assert held.reason == (
        f"Stage Planner held back (urgent_new_topic). Director: {OPENING_REASON}"
    )
    assert held.turns_held == previous.turns_held + 1
    assert (held.drift_count, held.drifted) == (0, False)
    assert held.due_journey_id is None


def test_asked_to_stop_holds_nothing_for_later() -> None:
    held = held_back_record(direction_record(), None, NotNowReason.ASKED_TO_STOP)

    assert held.held_journey_id is None
    assert held.turns_held == 1


def test_a_hold_back_without_a_valid_reason_still_counts_as_due() -> None:
    record = direction_record()

    held = held_back_record(record, None, None)

    assert held.due_journey_id == record.due_journey_id
    assert held.held_journey_id == record.journey_id
    assert held.reason.startswith("Stage Planner held back without a valid reason.")


def test_the_held_note_to_the_director_no_longer_says_only_upset() -> None:
    assert "something more pressing came up" in HELD_NOTE


def directions(world: World) -> list[dict[str, object]]:
    """The stored Direction records, oldest first."""
    return rows(world, "SELECT * FROM directions ORDER BY position")


def casual_planner_sees(world: World) -> str:
    """What the latest Casual Planner call was given."""
    return world.chat_model.casual_planner_calls[-1].history[0].text


def opening(world: World) -> None:
    """Start a Conversation with casual chat, then Validate is due."""
    send(world.client, world.chat_model, world.clock, "Turkey was amazing")


def test_the_understand_planner_is_told_the_directors_reason(world: World) -> None:
    at_explore_together(world)
    opening(world)

    say(
        world,
        "For sure man",
        stage_plan_answer(MOVING_AIM),
        director=director_answer("understand", 1, OPENING_REASON),
    )

    assert DIRECTOR_REASON_LINE.format(reason=OPENING_REASON) in planner_sees(world)
    assert "casual_planner" not in latest_turn(world)
    assert MOVING_AIM in world.chat_model.calls[-1].instructions
    assert directions(world)[-1]["direction"] == "understand"
    assert len(world.chat_model.understand_stage_planner_calls) == 1


def test_a_valid_not_now_goes_to_the_casual_planner_with_the_journey_held(
    world: World,
) -> None:
    at_explore_together(world)
    opening(world)

    say(
        world,
        "can we not do this today?",
        stage_plan_answer(HOLDING_AIM, lead_move=None, not_now_reason="asked_to_stop"),
        director=director_answer("understand", 1, OPENING_REASON),
    )

    turn = latest_turn(world)
    assert turn.index("understand_stage_planner") < turn.index("casual_planner")
    assert turn.count("understand_stage_planner") == 1
    shown = casual_planner_sees(world)
    assert "A Journey is held open" in shown
    assert "not now: asked_to_stop" in shown
    assert OPENING_REASON in shown
    record = directions(world)[-1]
    assert record["direction"] == "casual"
    assert record["journey_id"] is None
    assert record["held_journey_id"] is None
    assert "asked_to_stop" in str(record["reason"])
    assert rows(world, "SELECT * FROM stage_plans") == []
    assert len(rows(world, "SELECT * FROM casual_plans")) == 2


def test_urgent_news_holds_the_journey_for_the_next_opening(world: World) -> None:
    _, journey_id = at_explore_together(world)
    opening(world)

    say(
        world,
        "I just lost my job",
        stage_plan_answer(
            "Be with them.", lead_move=None, not_now_reason="urgent_new_topic"
        ),
        director=director_answer("understand", 1, OPENING_REASON),
    )

    record = directions(world)[-1]
    assert record["direction"] == "casual"
    assert record["held_journey_id"] == journey_id
    assert record["due_journey_id"] is None


def test_a_hold_back_with_no_reason_is_retried_then_goes_casual_and_is_logged(
    world: World,
) -> None:
    _, journey_id = at_explore_together(world)
    opening(world)
    held_back = stage_plan_answer(HOLDING_AIM, lead_move=None)
    world.chat_model.script_understand_stage_planner(held_back)

    say(
        world,
        "For sure man",
        held_back,
        director=director_answer("understand", 1, OPENING_REASON),
    )

    turn = latest_turn(world)
    assert turn.count("understand_stage_planner") == 2
    assert "casual_planner" in turn
    first, second = world.chat_model.understand_stage_planner_calls[-2:]
    assert "Move the step" not in first.history[0].text
    assert "Move the step" in second.history[0].text
    assert HELD_BACK_WITHOUT_VALID_REASON in casual_planner_sees(world)
    record = directions(world)[-1]
    assert record["direction"] == "casual"
    assert record["held_journey_id"] == journey_id
    assert str(record["reason"]).startswith(
        "Stage Planner held back without a valid reason."
    )


def test_a_retry_that_moves_the_step_is_used(world: World) -> None:
    at_explore_together(world)
    opening(world)
    world.chat_model.script_understand_stage_planner(
        stage_plan_answer(HOLDING_AIM, lead_move=None)
    )

    say(
        world,
        "One hundred percent",
        stage_plan_answer(MOVING_AIM),
        director=director_answer("understand", 1, OPENING_REASON),
    )

    turn = latest_turn(world)
    assert turn.count("understand_stage_planner") == 2
    assert "casual_planner" not in turn
    assert MOVING_AIM in world.chat_model.calls[-1].instructions
    assert directions(world)[-1]["direction"] == "understand"
    [plan] = rows(world, "SELECT * FROM stage_plans")
    assert plan["form"]["step_aim"] == MOVING_AIM


def test_a_valid_not_now_on_a_reflect_journey_goes_casual(world: World) -> None:
    ready(world, "meaning")

    shown = take_step(
        world,
        "can we not do this today?",
        stage_plan_answer(HOLDING_AIM, lead_move=None, not_now_reason="asked_to_stop"),
    )

    assert DIRECTOR_REASON_LINE.format(reason="They raised it.") in shown
    assert "casual_planner" in latest_turn(world)
    assert directions(world)[-1]["direction"] == "casual"


def test_a_valid_not_now_on_an_act_journey_goes_casual(world: World) -> None:
    acting(world)
    at_act_step(world, "choose_a_change")
    world.clock.advance(timedelta(minutes=1))

    shown = take_act_step(
        world,
        "I just lost my job",
        stage_plan_answer(
            "Be with them.", lead_move=None, not_now_reason="urgent_new_topic"
        ),
    )

    assert DIRECTOR_REASON_LINE.format(reason="On it.") in shown
    assert "casual_planner" in latest_turn(world)
    record = directions(world)[-1]
    assert record["direction"] == "casual"
    assert record["held_journey_id"] is not None


def test_the_eval_checks_whether_a_plan_moves_the_step_or_holds_back() -> None:
    moving = StagePlanForm(step_aim=MOVING_AIM, lead_move="Get curious")
    holding = StagePlanForm(step_aim=HOLDING_AIM)
    stopped = StagePlanForm(
        step_aim=HOLDING_AIM, not_now_reason=NotNowReason.ASKED_TO_STOP
    )

    assert check_opening("moves", moving).passed
    assert not check_opening("moves", holding).passed
    assert not check_opening("moves", stopped).passed
    assert check_opening("asked_to_stop", stopped).passed
    assert not check_opening("urgent_new_topic", stopped).passed
