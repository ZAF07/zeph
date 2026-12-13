from datetime import timedelta
from typing import Any
from uuid import UUID

from companion.core.direction_rules import (
    FAILED_KEEP_REASON,
    FOLLOW_UP_REASON,
    KEPT_DRIFTING_REASON,
    OVERWHELMED_REASON,
    PULL_BACK_NOTE,
)
from companion.core.stage_planner import (
    ASK_TO_GO_ON_AIM,
)
from tests.fakes import (
    FakeChatChannel,
    director_answer,
    journey_check_answer,
    stage_plan_answer,
    understanding_answer,
)
from tests.telegram_helpers import send_to_webhook, telegram_text_update
from tests.test_conversation_director import (
    PLAIN_NAME,
    directions,
    director_sees,
    started_reflect_journey,
)
from tests.test_journey_follow_ups import agreed_for, move_clock_to, onboard, singapore
from tests.test_journeys import MEANING_AIM, World, end_now, rows, world
from tests.test_understand_stage_planner import planner_sees, say, understand_journey

__all__ = ["world"]

DRIFTED = "Talking about the football now."


def turn(world: World, message: str, drift: bool = False, planned: bool = True) -> None:
    """Send a message the Director holds on the Reflect Journey, a minute later.

    Args:
        world: The running app.
        message: The User's text.
        drift: Whether the Director says it drifted.
        planned: Whether the Reflect Stage Planner's call is expected, so it
            is scripted; not when the reply asks whether to go on or goes
            Casual.
    """
    world.clock.advance(timedelta(minutes=1))
    world.chat_model.script_director(
        director_answer("reflect", 1, DRIFTED if drift else "On the step.", drift)
    )
    world.chat_model.script("mm, tell me more")
    if planned:
        world.chat_model.script_reflect_stage_planner(stage_plan_answer(MEANING_AIM))
    send_to_webhook(world.client, telegram_text_update(message))


def drift_past_the_limit(world: World) -> None:
    """One message on the step, then three Drifts: two pulled back, one asked."""
    turn(world, "Dave asked again, ugh")
    turn(world, "anyway did you see the match last night?", drift=True)
    turn(world, "what a goal though", drift=True)
    turn(world, "I might go to the next home game", drift=True, planned=False)


def asks(world: World) -> list[dict[str, Any]]:
    """Every Journey ask kept, with its step's name."""
    return rows(
        world,
        "SELECT s.step, a.raised_by FROM journey_asks a "
        "JOIN journey_steps s ON s.id = a.journey_step_id ORDER BY a.asked_at",
    )


def records(world: World) -> list[tuple[str, int, bool]]:
    """Each Direction record's direction, drift count and whether it drifted."""
    return [
        (record["direction"], record["drift_count"], record["drifted"])
        for record in directions(world)
    ]


def journey(world: World, journey_id: UUID) -> dict[str, Any]:
    """The stored Journey."""
    [row] = rows(
        world, f"SELECT status, brush_offs FROM journeys WHERE id = '{journey_id}'"
    )
    return row


def planner_inputs(world: World) -> list[str]:
    """What each Reflect Stage Planner call was given."""
    return [
        call.history[0].text for call in world.chat_model.reflect_stage_planner_calls
    ]


def test_two_drifts_are_pulled_back_then_the_third_asks_whether_to_go_on(
    world: World,
) -> None:
    journey_id = started_reflect_journey(world)

    drift_past_the_limit(world)

    assert records(world) == [
        ("reflect", 0, False),
        ("reflect", 1, True),
        ("reflect", 2, True),
        ("reflect", 3, True),
    ]
    inputs = planner_inputs(world)
    assert len(inputs) == 3
    assert PULL_BACK_NOTE not in inputs[0]
    assert PULL_BACK_NOTE in inputs[1]
    assert PULL_BACK_NOTE in inputs[2]
    reply = world.chat_model.calls[-1].instructions
    assert ASK_TO_GO_ON_AIM in reply
    assert MEANING_AIM not in reply
    assert journey(world, journey_id) == {"status": "active", "brush_offs": 0}
    assert "drift count 2" in director_sees(world)


def test_saying_go_on_gets_fresh_pull_backs(world: World) -> None:
    started_reflect_journey(world)
    drift_past_the_limit(world)

    turn(world, "haha sorry, yes let's go on")
    turn(world, "oh and the weather is great", drift=True)

    assert records(world)[-2:] == [("reflect", 0, False), ("reflect", 1, True)]
    assert PULL_BACK_NOTE in planner_inputs(world)[-1]


def test_drifting_again_instead_of_answering_goes_casual_and_is_judged_a_brush_off(
    world: World,
) -> None:
    journey_id = started_reflect_journey(world)
    drift_past_the_limit(world)
    casual_before = len(world.chat_model.casual_planner_calls)

    turn(world, "anyway the beach this weekend!", drift=True, planned=False)
    end_now(world, {"item": 1, "answer": "brushed_off", "time": None, "outcome": None})

    last = directions(world)[-1]
    assert (last["direction"], last["reason"]) == ("casual", KEPT_DRIFTING_REASON)
    assert len(world.chat_model.casual_planner_calls) == casual_before + 1
    assert journey(world, journey_id) == {"status": "active", "brush_offs": 1}


def test_the_understand_stage_planner_is_told_to_pull_them_back(
    world: World,
) -> None:
    understand_journey(world)
    say(world, "my manager dumped another project on me", stage_plan_answer())
    assert PULL_BACK_NOTE not in planner_sees(world)

    say(
        world,
        "anyway did you see the match?",
        stage_plan_answer(),
        director=director_answer("understand", 1, DRIFTED, drift=True),
    )

    assert PULL_BACK_NOTE in planner_sees(world)
    assert records(world)[-1] == ("understand", 1, True)

    on_topic = "I used to tease them about never texting first"
    say(
        world,
        on_topic,
        stage_plan_answer(),
        check=journey_check_answer(
            memory_updates={
                "words": [{"quote": on_topic, "fit": "fits", "part": "the reaction"}]
            }
        ),
        director=director_answer("understand", 1, DRIFTED, drift=True),
    )

    assert PULL_BACK_NOTE not in planner_sees(world)
    assert records(world)[-1] == ("understand", 1, False)


def test_overwhelmed_mid_journey_goes_casual_with_no_pull_back_or_drift(
    world: World,
) -> None:
    journey_id = started_reflect_journey(world)
    turn(world, "Dave asked again, ugh")
    turn(world, "anyway the match", drift=True)
    director_calls = len(world.chat_model.director_calls)
    planner_calls = len(world.chat_model.reflect_stage_planner_calls)

    world.clock.advance(timedelta(minutes=1))
    world.chat_model.script_understanding(
        understanding_answer(mood="desperate", intensity="high", distress="overwhelmed")
    )
    world.chat_model.script("I'm here.")
    send_to_webhook(world.client, telegram_text_update("I can't cope today"))

    assert len(world.chat_model.director_calls) == director_calls
    assert len(world.chat_model.reflect_stage_planner_calls) == planner_calls
    last = directions(world)[-1]
    assert last["direction"] == "casual"
    assert last["reason"] == OVERWHELMED_REASON
    assert last["drift_count"] == 0
    assert not last["drifted"]
    assert journey(world, journey_id) == {"status": "active", "brush_offs": 0}


def test_the_ask_on_an_understand_get_context_step_is_kept_and_judged(
    world: World,
) -> None:
    understand_journey(world)
    say(world, "my manager dumped another project on me", stage_plan_answer())
    for message in ("anyway the match", "what a goal"):
        say(
            world,
            message,
            stage_plan_answer(),
            director=director_answer("understand", 1, DRIFTED, drift=True),
        )
    planner_calls = len(world.chat_model.understand_stage_planner_calls)
    world.clock.advance(timedelta(minutes=1))
    world.chat_model.script_director(
        director_answer("understand", 1, DRIFTED, drift=True)
    )
    world.chat_model.script("mm, tell me more")
    send_to_webhook(world.client, telegram_text_update("tickets for the next game"))

    assert len(world.chat_model.understand_stage_planner_calls) == planner_calls
    assert ASK_TO_GO_ON_AIM in world.chat_model.calls[-1].instructions
    assert asks(world) == [{"step": "get_context", "raised_by": "zeph"}]
    assert records(world)[-1] == ("understand", 3, True)


def test_a_reply_to_a_sent_follow_up_starts_in_its_journeys_stage(
    world: World, chat_channel: FakeChatChannel
) -> None:
    onboard(world)
    at = singapore(2, 19)
    agreed_for(world, at)
    move_clock_to(world, at)
    world.scheduler.tick()
    world.clock.advance(timedelta(hours=1))
    [journey_row] = rows(world, "SELECT id FROM journeys")
    planner_calls_before = len(world.chat_model.reflect_stage_planner_calls)

    world.chat_model.script_director(RuntimeError("model down"))
    world.chat_model.script_reflect_stage_planner(stage_plan_answer(MEANING_AIM))
    world.chat_model.script("mm, tell me more")
    send_to_webhook(
        world.client, telegram_text_update("yeah ok, it's mostly with my boss")
    )

    follow_up_record, reply_record = directions(world)[-2:]
    assert follow_up_record["direction"] == "reflect"
    assert follow_up_record["journey_id"] == journey_row["id"]
    assert follow_up_record["reason"] == FOLLOW_UP_REASON
    assert follow_up_record["turns_held"] == 0
    assert "set by the Follow-up Zeph sent" in director_sees(world)
    assert reply_record["direction"] == "reflect"
    assert reply_record["journey_id"] == journey_row["id"]
    assert reply_record["reason"] == FAILED_KEEP_REASON
    assert reply_record["turns_held"] == 1
    assert len(world.chat_model.reflect_stage_planner_calls) == planner_calls_before + 1


def test_a_follow_up_due_mid_conversation_is_shown_to_the_director(
    world: World,
) -> None:
    onboard(world)
    at = singapore(2, 19)
    agreed_for(world, at)
    move_clock_to(world, at - timedelta(minutes=5))
    world.chat_model.script_director(director_answer())
    world.chat_model.script("hey!")
    send_to_webhook(world.client, telegram_text_update("hey, long day"))
    move_clock_to(world, at)
    world.scheduler.tick()

    world.chat_model.script_director(director_answer())
    world.chat_model.script("ha, same")
    send_to_webhook(world.client, telegram_text_update("just got home"))

    assert (
        "Follow-up due at the time they agreed (switch to it at the next opening)"
        in director_sees(world)
    )


def test_the_director_is_told_the_drift_count_of_the_current_direction(
    world: World,
) -> None:
    started_reflect_journey(world)
    turn(world, "Dave asked again, ugh")
    turn(world, "anyway the match", drift=True)

    turn(world, "ok back to it")

    assert (
        f"Current Direction: Reflect on {PLAIN_NAME}, held 2 turns; drift count 1."
        in director_sees(world)
    )
