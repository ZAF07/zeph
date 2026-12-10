from companion.core.journey_rules import STEP_GOALS
from companion.core.models import JourneyStepName
from companion.core.reflect_steps import ORIGINS_GUIDANCE, WHAT_I_SEE_NOW_GUIDANCE
from tests.fakes import stage_plan_answer, step_check_answer
from tests.knowledge_base_helpers import add_knowledge, knowledge_version
from tests.test_curiosity_pace_in_replies import send
from tests.test_formulation_sharing import PLEASING_HYPOTHESIS
from tests.test_gap_match import keep_gap_note_on
from tests.test_journeys import (
    MEANING_AIM,
    World,
    end_now,
    invited,
    journey_steps,
    rows,
    take_step,
    the_journey,
)
from tests.test_learning_aim import MONEY_AIM
from tests.test_reflect_steps import (
    MEANING_SAID,
    SEE_NOW,
    home,
    ready,
    world,
)

__all__ = ["world"]

WEEKEND = "my manager asked about the weekend and I said yes again"
GAP_QUOTE = "I even said yes to my sister's move on my only free day"
NOT_THERE = "I'd rather not get into my childhood tbh"


def flagged(step_aim: str = "Ask them to say it in their own words.") -> str:
    """A Reflect Stage Planner answer that flags the Step Check."""
    return stage_plan_answer(step_aim, check_step_exit=True)


def latest_turn(world: World) -> list[str]:
    """The model calls since the latest Director call, in order."""
    order = world.chat_model.call_order
    last_director = len(order) - 1 - order[::-1].index("conversation_director")
    return order[last_director:]


def reply_told(world: World) -> str:
    """What the latest reply call was told."""
    return world.chat_model.calls[-1].instructions


def test_the_director_picks_reflect_and_the_planner_sees_only_its_stage(
    world: World,
) -> None:
    ready(world, "meaning")
    add_knowledge(
        world.engine,
        world.embedder,
        knowledge_version(
            "Weekend guilt",
            "Saying yes to the manager about the weekend.",
            type="concept",
        ),
    )
    add_knowledge(
        world.engine,
        world.embedder,
        knowledge_version(
            "Fear of conflict",
            "Saying yes to the manager about the weekend to avoid a fight.",
            type="mechanism",
        ),
    )
    send(
        world.client,
        world.chat_model,
        world.clock,
        "money is tight this month",
        learning_aim={**MONEY_AIM},
    )
    keep_gap_note_on(world, the_journey(world)["id"], GAP_QUOTE)

    shown = take_step(world, WEEKEND)

    turn = latest_turn(world)
    assert (
        turn.index("conversation_director")
        < turn.index("reflect_stage_planner")
        < turn.index("reply")
    )
    assert "casual_planner" not in turn
    assert "understand_stage_planner" not in turn
    assert "Reflect, step Meaning." in shown
    assert STEP_GOALS[JourneyStepName.MEANING] in shown
    assert world.seeded_settings["exit_criteria_meaning"] in shown
    assert PLEASING_HYPOTHESIS in shown
    assert GAP_QUOTE in shown
    assert "Weekend guilt (concept" in shown
    assert "Fear of conflict" not in shown
    assert MONEY_AIM["aim"] not in shown
    assert "Curiosit" not in shown
    assert "Learning Aim" not in shown
    told = reply_told(world)
    assert MEANING_AIM in told
    assert PLEASING_HYPOTHESIS in told
    *_, plan = rows(world, "SELECT * FROM stage_plans ORDER BY made_at")
    assert (plan["journey_id"], plan["step"]) == (the_journey(world)["id"], "meaning")
    calls = rows(
        world, "SELECT * FROM model_calls WHERE step = 'reflect_stage_planner'"
    )
    assert [call["error"] for call in calls] == [None, None]


def test_a_flagged_step_check_moves_a_reflect_step_mid_conversation(
    world: World,
) -> None:
    ready(world, "meaning")
    take_step(world, "hey, long day")

    take_step(
        world,
        f"honestly {MEANING_SAID}",
        plan=flagged(),
        check=step_check_answer("reached", MEANING_SAID, "names work and their mum"),
    )

    turn = latest_turn(world)
    assert turn.index("reply") < turn.index("step_check")
    checked = world.chat_model.step_check_calls[-1].history[0].text
    assert "The step: Reflect, Meaning." in checked
    meaning = journey_steps(world)["meaning"]
    assert (meaning["status"], meaning["outcome"]) == ("reached", MEANING_SAID)
    assert meaning["outcome_context"]["note"] == "names work and their mum"
    assert meaning["outcome_context"]["exchange"]
    shown = take_step(world, "yeah, it's a lot")
    assert "Reflect, step Origins." in shown
    assert MEANING_SAID in shown
    assert ORIGINS_GUIDANCE in reply_told(world)


def test_what_i_see_now_keeps_the_reflection_word_for_word_mid_conversation(
    world: World,
) -> None:
    ready(world, "what_i_see_now", meaning=MEANING_SAID)

    take_step(
        world,
        f"I think {SEE_NOW}, really",
        plan=flagged(),
        check=step_check_answer("reached", SEE_NOW, "says what they now see"),
    )

    assert WHAT_I_SEE_NOW_GUIDANCE in reply_told(world)
    [reflection] = rows(world, "SELECT * FROM reflections")
    assert reflection["text"] == SEE_NOW
    journey = the_journey(world)
    assert reflection["journey_id"] == journey["id"]
    assert journey["status"] == "ended"
    [shown] = home(world)["reflections"]
    assert shown["text"] == SEE_NOW
    assert take_step(world, "thanks, that helps") == ""


def test_origins_is_skipped_when_they_dont_want_to_go_there(world: World) -> None:
    ready(world, "origins", meaning=MEANING_SAID)

    take_step(
        world,
        f"{NOT_THERE}, can we not",
        plan=flagged("Gently ask where it might have started."),
        check=step_check_answer("skipped", NOT_THERE, "would rather not go there"),
    )

    origins = journey_steps(world)["origins"]
    assert (origins["status"], origins["outcome"]) == ("skipped", None)
    assert the_journey(world)["brush_offs"] == 0
    assert "Reflect, step Costs and gains." in take_step(world, "anyway")


def test_a_reflect_quote_not_in_their_messages_is_refused(world: World) -> None:
    ready(world, "what_i_see_now", meaning=MEANING_SAID)

    take_step(
        world,
        "yeah true",
        plan=flagged(),
        check=step_check_answer("reached", "They see they give themselves away."),
    )

    assert rows(world, "SELECT * FROM reflections") == []
    assert journey_steps(world)["what_i_see_now"]["status"] == "in_progress"
    assert the_journey(world)["status"] == "active"


def test_an_unflagged_reflect_reply_makes_no_step_check_call(world: World) -> None:
    ready(world, "meaning")

    take_step(world, f"honestly {MEANING_SAID}")

    assert world.chat_model.step_check_calls == []
    assert journey_steps(world)["meaning"]["status"] == "in_progress"


def test_the_casual_planners_call_no_longer_shows_reflect_steps(world: World) -> None:
    ready(world, "origins", meaning=MEANING_SAID)

    shown = send(world.client, world.chat_model, world.clock, "hello again")

    assert "Journey next steps" not in shown
    assert "step Origins" not in shown
    assert ORIGINS_GUIDANCE not in shown
    assert "start Reflect invitation" not in shown
    assert journey_steps(world)["origins"]["status"] == "pending"


def test_an_invitation_reply_keeps_one_ask_and_starts_no_step(
    world: World,
) -> None:
    invited(world)

    take_step(world, "maybe, what would that look like?")
    take_step(world, "hmm, not sure yet")

    assert len(rows(world, "SELECT * FROM journey_asks")) == 1
    assert {step["status"] for step in journey_steps(world).values()} == {"pending"}


def test_a_step_the_step_check_skipped_is_left_alone_at_conversation_end(
    world: World,
) -> None:
    ready(world, "origins", meaning=MEANING_SAID)
    take_step(
        world,
        f"{NOT_THERE}, can we not",
        plan=flagged(),
        check=step_check_answer("skipped", NOT_THERE, "would rather not go there"),
    )

    end_now(world, {"item": 1, "answer": "brushed_off", "time": None, "outcome": None})

    assert journey_steps(world)["origins"]["status"] == "skipped"
    assert the_journey(world)["brush_offs"] == 0


def test_moving_through_steps_in_one_chat_keeps_an_ask_per_step(world: World) -> None:
    ready(world, "meaning")

    take_step(
        world,
        f"honestly {MEANING_SAID}",
        plan=flagged(),
        check=step_check_answer("reached", MEANING_SAID, "names work and their mum"),
    )
    take_step(world, "hm, where it started? not sure")

    asks = rows(world, "SELECT raised_by FROM journey_asks")
    assert [ask["raised_by"] for ask in asks] == ["zeph", "zeph", "zeph"]
