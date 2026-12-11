import json
from datetime import timedelta

from sqlalchemy import text

from companion.core.direction_rules import PULL_BACK_NOTE
from companion.core.journey_evidence import NO_CONTEXT
from companion.core.journey_rules import STEP_GOALS
from companion.core.models import JourneyStepName
from tests.fakes import (
    FakeChatChannel,
    director_answer,
    stage_plan_answer,
    step_check_answer,
)
from tests.knowledge_base_helpers import add_knowledge, knowledge_version
from tests.telegram_helpers import auth_headers, send_to_webhook, telegram_text_update
from tests.test_act_steps import (
    GOAL_SAID,
    PRACTICE,
    TRIED_SAID,
    act_journey,
    act_steps,
    acting,
    at_act_step,
    planned,
    publish_practice,
    take_act_step,
    the_change_plan,
    world,
)
from tests.test_curiosity_pace_in_replies import send
from tests.test_journeys import World, end_now, rows
from tests.test_learning_aim import MONEY_AIM

__all__ = ["world"]

SECOND_TRY = "I tried again with my sister and managed a soft no"


def flagged(step_aim: str = "Ask them to say it in their own words.") -> str:
    """An Act Stage Planner answer that flags the Step Check."""
    return stage_plan_answer(step_aim, check_step_exit=True)


def picked(practice: str, quote: str) -> str:
    """A Step Check answer: Pick a practice reached with a practice."""
    return json.dumps(
        {
            "result": "reached",
            "quote": quote,
            "note": "they chose one",
            "points": [],
            "practice": practice,
        }
    )


def latest_turn(world: World) -> list[str]:
    """The model calls since the latest Director call, in order."""
    order = world.chat_model.call_order
    last_director = len(order) - 1 - order[::-1].index("conversation_director")
    return order[last_director:]


def test_the_director_picks_act_and_the_planner_sees_only_published_practices(
    world: World,
) -> None:
    item_id = acting(world)
    publish_practice(world, targets=item_id)
    add_knowledge(
        world.engine,
        world.embedder,
        knowledge_version(
            "Weekend guilt", "Saying yes to extra work at the weekend.", type="concept"
        ),
    )
    send(
        world.client,
        world.chat_model,
        world.clock,
        "money is tight this month",
        learning_aim={**MONEY_AIM},
    )
    at_act_step(world, "pick_a_practice")

    shown = take_act_step(world, "I keep saying yes to extra work at the weekend")

    turn = latest_turn(world)
    assert (
        turn.index("conversation_director")
        < turn.index("act_stage_planner")
        < turn.index("reply")
    )
    assert "casual_planner" not in turn
    assert "Act, step Pick a practice." in shown
    assert STEP_GOALS[JourneyStepName.PICK_A_PRACTICE] in shown
    assert world.seeded_settings["exit_criteria_pick_a_practice"] in shown
    assert f"[1] {PRACTICE} (practice" in shown
    assert "Weekend guilt" not in shown
    assert MONEY_AIM["aim"] not in shown
    assert "Curiosit" not in shown
    assert "Learning Aim" not in shown
    [plan] = rows(world, "SELECT * FROM stage_plans WHERE step = 'pick_a_practice'")
    assert plan["journey_id"] == act_journey(world)["id"]
    calls = rows(world, "SELECT * FROM model_calls WHERE step = 'act_stage_planner'")
    assert [call["error"] for call in calls] == [None, None]


def test_the_casual_planners_call_no_longer_shows_act_steps(world: World) -> None:
    item_id = acting(world)
    publish_practice(world, targets=item_id)
    at_act_step(world, "pick_a_practice")
    world.chat_model.script_knowledge_fit_check('{"fits": []}')

    shown = send(world.client, world.chat_model, world.clock, "hello again")

    assert "Journey next steps" not in shown
    assert "step Pick a practice" not in shown
    assert PRACTICE not in shown
    pick_id = act_steps(world)["pick_a_practice"]["id"]
    assert (
        rows(world, f"SELECT * FROM journey_asks WHERE journey_step_id = '{pick_id}'")
        == []
    )


def test_choose_a_change_reached_mid_conversation_keeps_the_goal_with_its_context(
    world: World,
) -> None:
    acting(world)

    take_act_step(
        world,
        f"honestly {GOAL_SAID}",
        plan=flagged(),
        check=step_check_answer("reached", GOAL_SAID, "names the change they want"),
    )

    turn = latest_turn(world)
    assert turn.index("reply") < turn.index("step_check")
    checked = world.chat_model.step_check_calls[-1].history[0].text
    assert "The step: Act, Choose a change." in checked
    change_plan = the_change_plan(world)
    assert change_plan["goal"] == GOAL_SAID
    assert change_plan["goal_context"]["note"] == "names the change they want"
    assert change_plan["goal_context"]["exchange"]
    assert act_steps(world)["choose_a_change"]["status"] == "reached"
    shown = take_act_step(world, "ok what now")
    assert "Act, step Pick a practice." in shown
    assert f'- Goal: "{GOAL_SAID}"' in shown
    assert "What it shows: names the change they want" in shown


def test_pick_a_practice_mid_conversation_keeps_a_practice_shown(
    world: World,
) -> None:
    item_id = acting(world)
    version_id = publish_practice(world, targets=item_id)
    at_act_step(world, "pick_a_practice")

    take_act_step(
        world,
        "the pause one sounds good",
        plan=flagged(),
        check=picked(PRACTICE, "the pause one sounds good"),
    )

    checked = world.chat_model.step_check_calls[-1].history[0].text
    assert f'Practices Zeph could offer: "{PRACTICE}"' in checked
    change_plan = the_change_plan(world)
    assert (change_plan["practice_version_id"], change_plan["practice_name"]) == (
        version_id,
        PRACTICE,
    )
    assert act_steps(world)["pick_a_practice"]["status"] == "reached"


def test_a_practice_not_in_the_knowledge_shown_is_refused(world: World) -> None:
    item_id = acting(world)
    publish_practice(world, targets=item_id)
    at_act_step(world, "pick_a_practice")

    take_act_step(
        world,
        "maybe I'll just do yoga",
        plan=flagged(),
        check=picked("Yoga", "maybe I'll just do yoga"),
    )

    assert the_change_plan(world)["practice_version_id"] is None
    assert act_steps(world)["pick_a_practice"]["status"] == "in_progress"


def tried_twice(world: World) -> None:
    """Agree a plan with two try times, then tell each try mid-Conversation."""
    first, second = planned(world, 3, 5)
    world.clock.advance(first - world.clock.now())
    take_act_step(
        world,
        f"so {TRIED_SAID}",
        plan=flagged(),
        check=step_check_answer("reached", TRIED_SAID, "the first try went ok"),
    )
    world.clock.advance(second - world.clock.now())
    take_act_step(
        world,
        f"update: {SECOND_TRY}",
        plan=flagged(),
        check=step_check_answer("reached", SECOND_TRY, "a second try, a soft no"),
    )


def test_each_try_keeps_its_exchange_and_note_also_before_the_last(
    world: World,
) -> None:
    tried_twice(world)

    first, second = the_change_plan(world)["tries"]
    assert (first["how_it_went"], second["how_it_went"]) == (TRIED_SAID, SECOND_TRY)
    assert first["context"]["note"] == "the first try went ok"
    assert second["context"]["note"] == "a second try, a soft no"
    assert any(TRIED_SAID in line["text"] for line in first["context"]["exchange"])

    end_now(world, {"item": 1, "answer": "reached", "outcome": SECOND_TRY})

    assert len(the_change_plan(world)["tries"]) == 2


def test_the_planner_and_step_check_are_shown_each_try_with_its_context(
    world: World,
) -> None:
    tried_twice(world)

    shown = take_act_step(world, "anyway")

    assert f'"{TRIED_SAID}"' in shown
    assert "What it shows: the first try went ok" in shown
    assert "What it shows: a second try, a soft no" in shown
    checked = world.chat_model.step_check_calls[-1].history[0].text
    assert "What it shows: the first try went ok" in checked


def test_goals_and_tries_kept_before_context_show_no_context(
    world: World, chat_channel: FakeChatChannel
) -> None:
    [first] = planned(world, 3)
    with world.engine.begin() as connection:
        connection.execute(
            text(
                "UPDATE change_plans SET tries = CAST(:tries AS jsonb), "
                "goal_context = NULL"
            ),
            {
                "tries": json.dumps(
                    [{"at": world.clock.now().isoformat(), "how_it_went": TRIED_SAID}]
                )
            },
        )
        connection.execute(
            text(
                "UPDATE journey_steps SET outcome = :goal "
                "WHERE step = 'choose_a_change'"
            ),
            {"goal": GOAL_SAID},
        )

    shown = take_act_step(world)
    chat_channel.sent.clear()
    world.clock.advance(first - world.clock.now() + timedelta(hours=8))
    world.scheduler.tick()

    assert f'- Goal: "{GOAL_SAID}" {NO_CONTEXT}' in shown
    assert f'"{TRIED_SAID}" {NO_CONTEXT}' in shown
    told = world.chat_model.journey_follow_up_calls[-1].history[0].text
    assert f'- Goal: "{GOAL_SAID}" {NO_CONTEXT}' in told
    assert told.count(GOAL_SAID) == 1
    assert f'"{TRIED_SAID}" {NO_CONTEXT}' in told


def test_the_follow_up_is_shown_the_tries_with_their_context(
    world: World, chat_channel: FakeChatChannel
) -> None:
    first, second, third = planned(world, 3, 5, 7)
    world.clock.advance(first - world.clock.now())
    take_act_step(
        world,
        f"so {TRIED_SAID}",
        plan=flagged(),
        check=step_check_answer("reached", TRIED_SAID, "the first try went ok"),
    )
    end_now(world)
    chat_channel.sent.clear()

    world.clock.advance(second - world.clock.now())
    world.scheduler.tick()

    told = world.chat_model.journey_follow_up_calls[-1].history[0].text
    assert "What it shows: the first try went ok" in told
    assert f'"{TRIED_SAID}"' in told


def test_a_review_mid_conversation_marks_the_change_plan_part_of_life(
    world: World,
) -> None:
    item_id = acting(world)
    at_act_step(world, "review", practice=publish_practice(world, targets=item_id))
    said = "I just do it now without thinking and it helps"

    take_act_step(
        world,
        said,
        plan=flagged(),
        check=step_check_answer("part_of_life", said, "it has stuck"),
    )

    change_plan = the_change_plan(world)
    assert (change_plan["review_result"], change_plan["status"]) == (
        "part_of_life",
        "completed",
    )
    assert act_journey(world)["status"] == "ended"


def test_delete_my_data_removes_the_tries_and_their_context(
    world: World,
) -> None:
    tried_twice(world)
    headers = auth_headers(world.auth_verifier, "user_maya")

    assert world.client.delete("/api/me/data", headers=headers).status_code == 204

    assert rows(world, "SELECT * FROM change_plans") == []


def test_account_deletion_removes_the_change_plan(world: World) -> None:
    tried_twice(world)
    headers = auth_headers(world.auth_verifier, "user_maya")

    assert world.client.delete("/api/me", headers=headers).status_code == 204

    assert rows(world, "SELECT * FROM change_plans") == []


def test_a_try_already_kept_is_not_kept_again(world: World) -> None:
    first, second = planned(world, 3, 5)
    world.clock.advance(first - world.clock.now())
    take_act_step(
        world,
        f"so {TRIED_SAID}",
        plan=flagged(),
        check=step_check_answer("reached", TRIED_SAID, "the first try went ok"),
    )

    take_act_step(
        world,
        "and it felt fine again today",
        plan=flagged(),
        check=step_check_answer("reached", TRIED_SAID, "the same try again"),
    )

    [kept] = the_change_plan(world)["tries"]
    assert kept["context"]["note"] == "the first try went ok"
    assert act_steps(world)["try_and_follow_up"]["scheduled_at"] == second


def test_a_try_told_after_the_one_the_step_check_kept_is_judged_at_the_end(
    world: World,
) -> None:
    first, _ = planned(world, 3, 5)
    world.clock.advance(first - world.clock.now())
    take_act_step(
        world,
        f"so {TRIED_SAID}",
        plan=flagged(),
        check=step_check_answer("reached", TRIED_SAID, "the first try went ok"),
    )
    take_act_step(world, f"update: {SECOND_TRY}")

    end_now(world, {"item": 1, "answer": "reached", "outcome": SECOND_TRY})

    tries = the_change_plan(world)["tries"]
    assert [item["how_it_went"] for item in tries] == [TRIED_SAID, SECOND_TRY]


def test_a_drift_on_an_act_journey_is_pulled_back_by_the_act_planner(
    world: World,
) -> None:
    acting(world)
    take_act_step(world, "ok so what do I change")
    world.clock.advance(timedelta(minutes=1))
    world.chat_model.script_director(
        director_answer("act", 1, "They went to the football.", drift=True)
    )
    world.chat_model.script_act_stage_planner(stage_plan_answer("Pull them back."))
    world.chat_model.script("ha, hold that thought")

    send_to_webhook(world.client, telegram_text_update("anyway did you see the match?"))

    shown = world.chat_model.act_stage_planner_calls[-1].history[0].text
    assert PULL_BACK_NOTE in shown
    latest = rows(world, "SELECT * FROM directions ORDER BY position DESC LIMIT 1")[0]
    assert (latest["direction"], latest["drifted"], latest["drift_count"]) == (
        "act",
        True,
        1,
    )
