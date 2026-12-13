from typing import Any

from sqlalchemy import text

from companion.adapters.postgres.repositories import build_postgres_repositories
from companion.core.understand_planner import NOT_KNOWN_YET_HEADING
from tests.fakes import stage_plan_answer
from tests.test_formulation_sharing import MISSING_EVIDENCE
from tests.test_journeys import World, rows, world
from tests.test_understand_stage_planner import (
    at_explore_together,
    planner_sees,
    reply_told,
    say,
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


def test_two_plans_in_a_row_that_ask_are_both_sent_as_planned(world: World) -> None:
    at_explore_together(world)
    say(
        world,
        "I shouldn't be setting expectations on them",
        stage_plan_answer(ASK_THE_MENTOR, asks_question=True),
    )

    say(
        world,
        "nah he's different",
        stage_plan_answer(ASK_DAY_TO_DAY, asks_question=True),
    )

    assert len(world.chat_model.understand_stage_planner_calls) == 2
    told = reply_told(world)
    assert ASK_DAY_TO_DAY in told
    assert "asks no question" not in told
    assert saved_asks(world) == [True, True]
    assert planner_shapes(world)[-1] == {
        "asked_a_question": True,
        "asked_again": False,
        "told_to_ask_nothing": False,
        "knowledge_rule": "ok",
    }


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
