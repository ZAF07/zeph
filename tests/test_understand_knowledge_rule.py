from collections.abc import Callable
from typing import Any

import pytest

from companion.core.knowledge_rule import (
    NO_ITEM_NOTE,
    NO_KNOWLEDGE_AIM,
    WEB_SOURCE_NOTE,
)
from companion.core.models import WebSearchResult
from companion.core.observations import GAP_NOTES_TO_OBSERVE
from tests.fakes import FakeWebSearch, stage_plan_answer
from tests.telegram_helpers import owner_headers
from tests.test_formulation_sharing import PLEASING_HYPOTHESIS
from tests.test_journeys import World, end_now, rows, world
from tests.test_understand_planner_questions import planner_shapes
from tests.test_understand_stage_planner import at_explore_together, reply_told, say

__all__ = ["world"]

THEY_SAID = "they listened, nothing changed"
REFRAME_AIM = "Say that telling them was theirs to do, and what they do next isn't."
OBSERVE_AIM = "Say it sounds more like a rule they landed on than what they feel."
MEANS = "They're just saying hi."
TOPIC = "what is and isn't in your control"
SOURCE = WebSearchResult(
    title="The dichotomy of control",
    url="https://example.org/dichotomy-of-control",
    content="Some things are up to us and some are not.",
)


def saved_forms(world: World) -> list[dict[str, Any]]:
    """Each saved Stage Plan's form, oldest first."""
    return [
        row["form"]
        for row in rows(world, "SELECT form FROM stage_plans ORDER BY position")
    ]


def gap_notes(world: World) -> list[dict[str, Any]]:
    """Every stored Gap note, oldest first."""
    return rows(world, "SELECT * FROM gap_notes ORDER BY position")


def explains_with_no_item(topic: str | None = None) -> str:
    """A plan that leads with Reframe and chooses no knowledge item."""
    return stage_plan_answer(REFRAME_AIM, lead_move="Reframe", topic=topic)


def interprets_with_no_item() -> str:
    """A plan that leads with Observe, reads into their words and chooses no item."""
    return stage_plan_answer(OBSERVE_AIM, lead_move="Observe", interprets=True)


@pytest.mark.parametrize(
    ("first_plan", "lead_move"),
    [(explains_with_no_item, "Reframe"), (interprets_with_no_item, "Observe")],
    ids=["explaining Move", "Observe that interprets"],
)
def test_an_explaining_plan_with_no_item_is_asked_again_and_the_second_is_used(
    world: World,
    web_search: FakeWebSearch,
    first_plan: Callable[[], str],
    lead_move: str,
) -> None:
    at_explore_together(world)
    world.chat_model.script_understand_stage_planner(first_plan())

    say(
        world,
        THEY_SAID,
        stage_plan_answer(
            REFRAME_AIM,
            lead_move=lead_move,
            knowledge=[1],
            knowledge_point="What others do with it isn't theirs to carry.",
        ),
    )

    calls = world.chat_model.understand_stage_planner_calls
    assert len(calls) == 2
    assert NO_ITEM_NOTE not in calls[0].history[0].text
    assert calls[1].history[0].text.endswith(NO_ITEM_NOTE)
    assert REFRAME_AIM in reply_told(world)
    [form] = saved_forms(world)
    assert form["knowledge_rule"] == "retried"
    assert len(form["knowledge"]) == 1
    assert planner_shapes(world)[-1]["knowledge_rule"] == "retried"
    assert gap_notes(world) == []
    assert web_search.queries == []


def test_still_no_item_writes_a_gap_note_and_plans_from_one_web_source(
    world: World, web_search: FakeWebSearch
) -> None:
    _, journey_id = at_explore_together(world)
    web_search.results = [SOURCE]
    world.chat_model.script_understand_stage_planner(
        explains_with_no_item(), explains_with_no_item(TOPIC)
    )

    say(world, THEY_SAID, explains_with_no_item(TOPIC))

    calls = world.chat_model.understand_stage_planner_calls
    assert len(calls) == 3
    assert web_search.queries == [TOPIC]
    assert (
        calls[2]
        .history[0]
        .text.endswith(
            WEB_SOURCE_NOTE.format(
                title=SOURCE.title, url=SOURCE.url, content=SOURCE.content
            )
        )
    )
    told = reply_told(world)
    assert REFRAME_AIM in told
    assert SOURCE.url not in told
    [form] = saved_forms(world)
    assert form["knowledge_rule"] == "web"
    assert form["web_source_url"] == SOURCE.url
    assert form["lead_move"] == "Reframe"
    [note] = gap_notes(world)
    assert note["kind"] == "missing_knowledge"
    assert note["journey_id"] == journey_id
    assert note["gap"] == TOPIC
    assert note["quote"] == THEY_SAID
    [usage] = rows(world, "SELECT web_search_count FROM daily_usage")
    assert usage["web_search_count"] == 1
    assert planner_shapes(world)[-1]["knowledge_rule"] == "web"

    end_now(world)

    [observing] = world.chat_model.observation_calls
    assert GAP_NOTES_TO_OBSERVE not in observing.history[0].text


@pytest.mark.parametrize("limit_used_up", [False, True])
def test_with_nothing_usable_from_the_web_the_reply_explains_nothing(
    world: World, web_search: FakeWebSearch, limit_used_up: bool
) -> None:
    at_explore_together(world)
    if limit_used_up:
        web_search.results = [SOURCE]
        response = world.client.patch(
            "/api/admin/settings",
            json={"values": {"web_search_daily_limit": 0}},
            headers=owner_headers(world.client, world.auth_verifier),
        )
        assert response.status_code == 200, response.text
    world.chat_model.script_understand_stage_planner(explains_with_no_item())

    say(world, THEY_SAID, explains_with_no_item())

    assert len(world.chat_model.understand_stage_planner_calls) == 2
    assert web_search.queries == ([] if limit_used_up else [MEANS])
    told = reply_told(world)
    assert NO_KNOWLEDGE_AIM in told
    assert REFRAME_AIM not in told
    assert PLEASING_HYPOTHESIS not in told
    assert "Reframe" not in told
    [form] = saved_forms(world)
    assert form["knowledge_rule"] == "fallback"
    assert form["lead_move"] is None
    assert form["asks_question"] is False
    assert form["web_source_url"] is None
    [note] = gap_notes(world)
    assert note["kind"] == "missing_knowledge"
    assert note["quote"] == THEY_SAID


def test_an_asking_plan_with_no_item_passes(
    world: World, web_search: FakeWebSearch
) -> None:
    at_explore_together(world)

    say(
        world,
        THEY_SAID,
        stage_plan_answer("Ask what they hoped would change.", asks_question=True),
    )

    assert len(world.chat_model.understand_stage_planner_calls) == 1
    assert "Ask what they hoped would change." in reply_told(world)
    [form] = saved_forms(world)
    assert form["knowledge_rule"] == "ok"
    assert gap_notes(world) == []
    assert web_search.queries == []
