from datetime import timedelta
from typing import Any

from fastapi.testclient import TestClient
from sqlalchemy import Engine

from companion.core.journey_rules import STEP_GOALS, STEPS_BY_STAGE
from companion.core.models import JourneyStage
from tests.fakes import (
    FakeAuthVerifier,
    FakeChatChannel,
    FakeClock,
    FakeEmbedder,
    FakeScheduler,
    ScriptedChatModel,
    director_answer,
    stage_plan_answer,
    without_times,
)
from tests.telegram_helpers import send_to_webhook, telegram_text_update
from tests.test_check_in_sending import set_up_user_with_check_ins
from tests.test_conversation_director import PLAIN_NAME, started_reflect_journey
from tests.test_formulation_sharing import (
    EXPLORATION_QUESTION,
    MISSING_EVIDENCE,
    PLEASING_HYPOTHESIS,
)
from tests.test_journey_nudge import casual_sees, casual_turn
from tests.test_journeys import MEANING_AIM, World, rows, world
from tests.test_woven_in_check_ins import (
    CHECK_IN_DUE,
    FOLLOW_UP_DESCRIPTION,
    open_a_conversation_until_due,
)

__all__ = ["world"]

REFLECT_EXIT_CRITERIA_KEYS = (
    "exit_criteria_meaning",
    "exit_criteria_origins",
    "exit_criteria_costs_and_gains",
    "exit_criteria_links",
    "exit_criteria_what_i_see_now",
)


def test_the_casual_planners_call_shows_no_step_goal_exit_criteria_or_formulation(
    world: World,
) -> None:
    started_reflect_journey(world)

    casual_turn(world, "hey, long day")

    shown = casual_sees(world)
    assert PLAIN_NAME in shown
    for step in STEPS_BY_STAGE[JourneyStage.REFLECT]:
        assert STEP_GOALS[step] not in shown
    for key in REFLECT_EXIT_CRITERIA_KEYS:
        assert world.seeded_settings[key] not in shown
    for formulation_detail in (
        PLEASING_HYPOTHESIS,
        EXPLORATION_QUESTION,
        MISSING_EVIDENCE,
    ):
        assert formulation_detail not in shown
    [form] = rows(world, "SELECT form FROM casual_plans")
    assert not {"journey_step", "formulations_said", "act_ask"} & set(form["form"])


def test_a_stage_planners_call_never_carries_a_woven_in_check_in(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    embedder: FakeEmbedder,
    clock: FakeClock,
    scheduler: FakeScheduler,
    seeded_settings: dict[str, Any],
    engine: Engine,
) -> None:
    set_up_user_with_check_ins(client, auth_verifier, chat_channel)
    on_journey = World(
        client,
        auth_verifier,
        chat_model,
        embedder,
        clock,
        scheduler,
        seeded_settings,
        engine,
    )
    started_reflect_journey(on_journey)
    open_a_conversation_until_due(client, chat_model, chat_channel, clock)
    clock.advance(timedelta(minutes=1))
    chat_model.script_director(director_answer("reflect", 1, "They raised it."))
    chat_model.script_reflect_stage_planner(stage_plan_answer(MEANING_AIM))
    chat_model.script("mm, where does it show up for you?")

    send_to_webhook(client, telegram_text_update("I said yes to everyone again"))

    [planner_call] = chat_model.reflect_stage_planner_calls
    assert CHECK_IN_DUE not in without_times(planner_call.history[0].text)
    reply_instructions = chat_model.calls[-1].instructions
    assert FOLLOW_UP_DESCRIPTION not in reply_instructions
    assert rows(on_journey, "SELECT * FROM check_ins WHERE woven_in") == []
