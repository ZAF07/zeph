import json
from datetime import timedelta

from companion.core.direction_rules import DUE_NOTE
from companion.core.stage_planner import RE_ANCHOR_NOTE
from tests.fakes import (
    casual_planner_answer,
    director_answer,
    stage_plan_answer,
)
from tests.telegram_helpers import send_to_webhook, telegram_text_update
from tests.test_conversation_director import (
    PLAIN_NAME,
    directions,
    director_sees,
    started_reflect_journey,
)
from tests.test_journeys import World, world
from tests.test_planner_split import casual_sees, casual_turn, reply_brief

__all__ = ["world"]


def old_nudge_answer() -> str:
    """A Casual Plan form that still answers "journey_nudge": "offer"."""
    answer = json.loads(casual_planner_answer())
    answer["journey_nudge"] = "offer"
    return json.dumps(answer)


def test_a_casual_reply_never_offers_a_nudge_and_the_due_journey_starts_at_an_opening(
    world: World,
) -> None:
    journey_id = started_reflect_journey(world)
    world.chat_model.script_reflect_stage_planner(
        stage_plan_answer("Ask what saying yes means to them.")
    )

    casual_turn(world, "ugh, the bus was late again", old_nudge_answer())

    shown = casual_sees(world)
    assert "nudge" not in shown.lower()
    assert PLAIN_NAME not in shown
    assert "nudge" not in reply_brief(world).lower()

    world.clock.advance(timedelta(minutes=1))
    world.chat_model.script_director(director_answer("reflect", 1, "An Opening."))
    world.chat_model.script("so, last time we were looking at saying yes")
    send_to_webhook(world.client, telegram_text_update("haha yeah"))

    seen = director_sees(world)
    assert "nudge" not in seen.lower()
    assert DUE_NOTE in seen
    last = directions(world)[-1]
    assert (last["direction"], last["journey_id"]) == ("reflect", journey_id)
    assert RE_ANCHOR_NOTE in reply_brief(world)
