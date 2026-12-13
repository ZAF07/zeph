from typing import Any

from sqlalchemy import text

from companion.adapters.postgres.repositories import build_postgres_repositories
from companion.core.question_rules import ONE_QUESTION_NOTE
from companion.core.understand_planner import ASK_NOTHING_NOTE, NOT_KNOWN_YET_HEADING
from tests.fakes import journey_check_answer, stage_plan_answer
from tests.telegram_helpers import owner_headers
from tests.test_formulation_sharing import MISSING_EVIDENCE
from tests.test_journeys import World, rows, world
from tests.test_model_call_log import list_traces, open_trace
from tests.test_understand_stage_planner import (
    YES,
    at_explore_together,
    planner_sees,
    reply_told,
    say,
    understand_journey,
)

__all__ = ["world"]

ASK_DAY_TO_DAY = "Ask what accepting them changes for them, day to day."
OFFER_THE_WISH = "Say they can drop the expectation and keep the wish."
ASK_THE_MENTOR = "Ask whether it's like that with their mentor too."


def planner_shapes(world: World) -> list[dict[str, Any] | None]:
    """The Stage Plan shape on each Understand Stage Planner call, in order."""
    return [
        row["stage_plan_shape"]
        for row in rows(
            world,
            "SELECT stage_plan_shape FROM model_calls "
            "WHERE step = 'understand_stage_planner' ORDER BY position",
        )
    ]


def saved_asks(world: World) -> list[bool]:
    """Whether each saved Stage Plan asks a question, oldest first."""
    return [
        row["form"]["asks_question"]
        for row in rows(world, "SELECT form FROM stage_plans ORDER BY position")
    ]


def test_the_planner_sees_what_zeph_doesnt_know_yet_and_no_ready_questions(
    world: World,
) -> None:
    at_explore_together(world)

    say(world, "I guess I'll accept them as they are", stage_plan_answer())

    shown = planner_sees(world)
    not_known = shown.split(NOT_KNOWN_YET_HEADING)[1].split("\n\n")[0]
    assert f"- {MISSING_EVIDENCE}" in not_known
    assert "What Zeph could ask" not in shown
    assert "Still missing" not in shown


def test_two_plans_in_a_row_that_ask_ask_the_planner_again_then_ask_nothing(
    world: World,
) -> None:
    at_explore_together(world)
    say(
        world,
        "I shouldn't be setting expectations on them",
        stage_plan_answer(ASK_THE_MENTOR, asks_question=True),
    )
    world.chat_model.script_understand_stage_planner(
        stage_plan_answer(ASK_DAY_TO_DAY, asks_question=True)
    )

    say(
        world,
        "nah he's different",
        stage_plan_answer(ASK_DAY_TO_DAY, asks_question=True),
    )

    calls = world.chat_model.understand_stage_planner_calls
    assert len(calls) == 3
    assert ONE_QUESTION_NOTE not in calls[1].history[0].text
    assert (
        f"{ASK_THE_MENTOR} (check: no, asked a question)." in calls[1].history[0].text
    )
    assert calls[2].history[0].text.endswith(ONE_QUESTION_NOTE)
    told = reply_told(world)
    assert ASK_NOTHING_NOTE in told
    assert "Get curious" not in told
    assert saved_asks(world) == [True, False]
    assert planner_shapes(world) == [
        {
            "asked_a_question": True,
            "asked_again": False,
            "told_to_ask_nothing": False,
            "knowledge_rule": "ok",
        },
        None,
        {
            "asked_a_question": True,
            "asked_again": True,
            "told_to_ask_nothing": True,
            "knowledge_rule": "ok",
        },
    ]


def test_a_second_answer_that_asks_nothing_is_used(world: World) -> None:
    at_explore_together(world)
    say(
        world,
        "I shouldn't be setting expectations on them",
        stage_plan_answer(ASK_THE_MENTOR, asks_question=True),
    )
    world.chat_model.script_understand_stage_planner(
        stage_plan_answer(ASK_DAY_TO_DAY, asks_question=True)
    )

    say(
        world,
        "nah he's different",
        stage_plan_answer(OFFER_THE_WISH),
    )

    told = reply_told(world)
    assert OFFER_THE_WISH in told
    assert ASK_DAY_TO_DAY not in told
    assert ASK_NOTHING_NOTE not in told
    assert planner_shapes(world)[-1] == {
        "asked_a_question": False,
        "asked_again": True,
        "told_to_ask_nothing": False,
        "knowledge_rule": "ok",
    }


def test_a_reply_that_offers_in_between_lets_the_next_one_ask(world: World) -> None:
    at_explore_together(world)
    say(
        world,
        "I shouldn't expect it",
        stage_plan_answer(ASK_THE_MENTOR, asks_question=True),
    )
    say(world, "he's different", stage_plan_answer(OFFER_THE_WISH))

    say(world, "yeah true", stage_plan_answer(ASK_DAY_TO_DAY, asks_question=True))

    assert len(world.chat_model.understand_stage_planner_calls) == 3
    assert ASK_NOTHING_NOTE not in reply_told(world)


def test_shares_permission_ask_never_blocks_the_sharing_reply(world: World) -> None:
    understand_journey(world, supporting=2)
    say(
        world,
        "my manager asked me to cover the weekend again",
        stage_plan_answer(
            "Ask whether they want to hear Zeph's theory.", asks_question=True
        ),
        journey_check_answer("to_share"),
    )

    say(
        world,
        YES,
        stage_plan_answer(
            "Share it and ask where it rings true, and where it doesn't.",
            asks_question=True,
        ),
        journey_check_answer("shared", YES, "said yes to hearing it"),
    )

    assert len(world.chat_model.understand_stage_planner_calls) == 2
    assert ASK_NOTHING_NOTE not in reply_told(world)
    assert saved_asks(world) == [True, True]


def test_the_admin_trace_shows_asked_a_question_and_asked_again(world: World) -> None:
    at_explore_together(world)
    say(
        world,
        "I shouldn't expect it",
        stage_plan_answer(ASK_THE_MENTOR, asks_question=True),
    )
    world.chat_model.script_understand_stage_planner(
        stage_plan_answer(ASK_DAY_TO_DAY, asks_question=True)
    )
    say(world, "he's different", stage_plan_answer(OFFER_THE_WISH))

    admin = owner_headers(world.client, world.auth_verifier)
    newest = next(
        trace
        for trace in list_traces(world.client, admin)
        if trace["kind"] == "message"
    )
    calls = open_trace(world.client, admin, newest["trace_id"])["calls"]
    shapes = [
        call["stage_plan_shape"]
        for call in calls
        if call["step"] == "understand_stage_planner"
    ]
    assert shapes == [
        None,
        {
            "asked_a_question": False,
            "asked_again": True,
            "told_to_ask_nothing": False,
            "knowledge_rule": "ok",
        },
    ]


def test_a_plan_saved_before_asks_question_was_kept_reads_as_not_asking(
    world: World,
) -> None:
    _, journey_id = at_explore_together(world)
    say(
        world,
        "I shouldn't expect it",
        stage_plan_answer(ASK_THE_MENTOR, asks_question=True),
    )
    with world.engine.begin() as connection:
        connection.execute(text("UPDATE stage_plans SET form = form - 'asks_question'"))

    [saved] = build_postgres_repositories(world.engine).stage_plans.list_for_journey(
        journey_id, 10
    )

    assert saved.form.step_aim == ASK_THE_MENTOR
    assert saved.form.asks_question is False
