from collections.abc import Sequence
from datetime import timedelta
from typing import Any

import pytest

from companion.core.models import JourneyStatus, JourneyStepName, JourneyStepStatus
from tests.fakes import director_answer, journey_check_answer, stage_plan_answer
from tests.knowledge_base_helpers import add_knowledge, knowledge_version
from tests.telegram_helpers import post_to_webhook, telegram_text_update
from tests.test_aware import QUOTE, SEES_IT, SUMMARY, reflect_journeys
from tests.test_conversation_director import directions
from tests.test_formulation_sharing import stored_formulation
from tests.test_formulations import formulation_answer, proposed
from tests.test_journey_memory import ANSWER, asking, questions
from tests.test_journeys import World, give_tier, rows, world
from tests.test_understand_stage_planner import (
    NOT_QUITE,
    REVISED_HYPOTHESIS,
    at_explore_together,
    say,
    step_status,
    stored_journey,
)

__all__ = ["world"]

ON_THE_STEP = stage_plan_answer("Stay with what happens when they don't text.")


def burst(world: World, texts: Sequence[str]) -> None:
    """Send texts so each one but the first drops the reply being written.

    Each text arrives while the reply to the ones before it is being written,
    before any of it is sent, as when a User keeps typing past the wait.

    Args:
        world: The running app.
        texts: The User's texts, in order.
    """
    world.clock.advance(timedelta(minutes=1))
    later_texts = list(texts[1:])

    def send_next_text() -> None:
        """Send the next text while the reply is being written."""
        post_to_webhook(world.client, telegram_text_update(later_texts.pop(0)))
        if later_texts:
            world.chat_model.before_next_reply = send_next_text

    if later_texts:
        world.chat_model.before_next_reply = send_next_text
    post_to_webhook(world.client, telegram_text_update(texts[0]))
    for _ in texts:
        world.client.timer.end_message_waits()


def count(world: World, table: str) -> int:
    """How many rows a table holds."""
    [row] = rows(world, f"SELECT count(*) AS n FROM {table}")
    return int(row["n"])


def evidence(world: World) -> list[dict[str, Any]]:
    """Every evidence link's Formulation, Observation and stance."""
    return rows(
        world,
        "SELECT formulation_id, observation_id, stance, reasoning "
        "FROM formulation_evidence ORDER BY observation_id",
    )


def test_a_burst_whose_replies_were_dropped_counts_one_drift(world: World) -> None:
    at_explore_together(world)
    say(world, "they never text first", ON_THE_STEP)
    drifted = director_answer("understand", 1, "Talking about work now.", drift=True)
    for _ in range(3):
        world.chat_model.script_director(drifted)
        world.chat_model.script_journey_check(journey_check_answer())
        world.chat_model.script_understand_stage_planner(ON_THE_STEP)
        world.chat_model.script("mm, tell me more")

    burst(world, ["anyway work was mad", "my boss again", "same as always"])

    assert len(world.chat_model.director_calls) == 4
    assert [(row["drifted"], row["drift_count"]) for row in directions(world)] == [
        (False, 0),
        (True, 1),
    ]
    assert count(world, "understandings") == 2
    assert count(world, "stage_plans") == 2


def test_a_dropped_reply_leaves_no_journey_memory_or_state_change(
    world: World,
) -> None:
    give_tier(world, "reflect")
    formulation_id, journey_id = at_explore_together(world)
    say(world, "they never text first", asking())
    before = stored_formulation(world.engine, formulation_id)
    world.chat_model.script_director(director_answer("understand", 1, "They see it."))
    world.chat_model.script_journey_check(
        journey_check_answer(
            "aware",
            QUOTE,
            "ties it to a real moment",
            memory_updates={
                "answered": [{"question": 1, "quote": ANSWER}],
                "words": [{"quote": QUOTE, "fit": "fits", "part": "the yes"}],
                "scope": "work, not friends",
            },
        )
    )
    world.chat_model.script(SUMMARY)
    world.chat_model.script_director(director_answer("understand", 1, "Go on."))
    world.chat_model.script_journey_check(journey_check_answer())
    world.chat_model.script_understand_stage_planner(ON_THE_STEP)
    world.chat_model.script("mm, tell me more")

    burst(world, [f"{SEES_IT}. {ANSWER}", "wait no"])

    assert [(row["status"], row["answer"]) for row in questions(world)] == [
        ("asked", None)
    ]
    assert count(world, "journey_matching_words") == 0
    after = stored_formulation(world.engine, formulation_id)
    assert (after["status"], after["scope"], after["recognised_at"]) == (
        before["status"],
        before["scope"],
        None,
    )
    journey = stored_journey(world, journey_id)
    assert journey.status == JourneyStatus.ACTIVE
    assert step_status(journey, JourneyStepName.AWARE) != JourneyStepStatus.REACHED
    assert reflect_journeys(world) == []
    assert len(directions(world)) == 2
    assert count(world, "stage_plans") == 2


@pytest.mark.parametrize(
    ("knowledge", "stances"),
    [(1, {1: "contradicts", 2: "contradicts", 3: "contradicts"}), (2, {})],
    ids=["same knowledge rewrites it", "other knowledge makes a new one"],
)
def test_a_dropped_reply_that_revised_the_formulation_leaves_it_as_it_was(
    world: World, knowledge: int, stances: dict[int, str]
) -> None:
    formulation_id, journey_id = at_explore_together(world)
    add_knowledge(
        world.engine,
        world.embedder,
        knowledge_version(
            "Conflict avoidance",
            "Giving in to stop an argument before it starts.",
            type="mechanism",
        ),
    )
    before = stored_formulation(world.engine, formulation_id)
    evidence_before = evidence(world)
    world.chat_model.script_formulations(
        formulation_answer(
            proposed(
                knowledge=knowledge,
                hypothesis=REVISED_HYPOTHESIS,
                evidence=stances or None,
            )
        )
    )
    revised = journey_check_answer("revised", NOT_QUITE, "the fight, not them")
    for check in (revised, journey_check_answer()):
        world.chat_model.script_director(director_answer("understand", 1, "Go on."))
        world.chat_model.script_journey_check(check)
        world.chat_model.script_understand_stage_planner(ON_THE_STEP)
        world.chat_model.script("mm, tell me more")

    burst(world, [NOT_QUITE, "if that makes sense"])

    assert len(world.chat_model.formulation_calls) == 1
    [after] = rows(world, "SELECT * FROM formulations")
    assert after["id"] == formulation_id
    assert (after["hypothesis"], after["status"], after["revised_at"]) == (
        before["hypothesis"],
        before["status"],
        None,
    )
    assert evidence(world) == evidence_before
    [journey] = rows(world, "SELECT id, status FROM journeys")
    assert (journey["id"], journey["status"]) == (journey_id, "active")
