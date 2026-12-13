"""A strong moment is a Lead: Zeph goes after one more Occasion (issue 05).

The test User lives in Asia/Singapore (UTC+8). The clock starts on Wed 11 Nov
2026 at 17:00 Singapore time.
"""

import logging
from dataclasses import replace
from datetime import date, timedelta
from typing import Any
from uuid import UUID

import pytest

from companion.core.direction_rules import DUE_NOTE
from companion.core.leads import (
    LEAD_ASK_FOR_REPLY,
    LEAD_ASK_ONCE_MORE_NOTE,
    LEAD_ASKED_FOR_CASUAL_PLANNER,
    LEAD_CARRIED_FOR_REPLY,
    LEAD_CLOSED_FOR_CASUAL_PLANNER,
    LEAD_FIRST_REASON,
    LEAD_FROM_EARLIER_CHAT,
    LEAD_GOAL,
    LEAD_HELD_BACK_WITHOUT_VALID_REASON,
    LEAD_MAY_STILL_WAIT,
    LEAD_MUST_BE_ASKED_NOW,
    LEAD_REFLECT_FOR_REPLY,
    LEAD_WAITS_FOR_PROMISED_TOPIC,
    PATTERNS_FOR_CASUAL_PLANNER,
)
from companion.core.models import CuriosityAim, CuriosityPurpose
from companion.core.promised_topics import PROMISED_TOPIC_FOR_REPLY
from tests.fakes import (
    casual_planner_answer,
    director_answer,
    stage_plan_answer,
    understanding_answer,
)
from tests.test_conversation_director import directions, director_sees
from tests.test_journey_manager import (
    PULL_BACK_NAME,
    journey_line,
    number_of,
    two_unstarted_journeys,
)
from tests.test_journeys import World, rows
from tests.test_promised_topics import (
    FAMILY,
    a_curiosity,
    chat,
    end_chat,
    reply_told,
    store,
    store_promised_topic,
    stored,
    world,
    world_in_utc,
)
from tests.test_understand_stage_planner import (
    at_explore_together,
    latest_turn,
    planner_sees,
    say,
)

__all__ = ["world", "world_in_utc"]

OPENING_LINE = (
    "my daughter and my twin never gave back the support I gave them. most "
    "people around me don't really care. I'm giving up on them"
)
MOMENT = (
    "when she needed support, her daughter and twin weren't there → she is "
    "giving up on them"
)
AIM = "whether this happens with other people too"
LEAD_OPEN = f"A Lead is open: {MOMENT}."
LEAD_QUESTION = "Has it happened with other people as well, or mostly them two?"
LEAD_ASK = LEAD_ASK_FOR_REPLY.format(moment=MOMENT)
LEAD_CARRIED = LEAD_CARRIED_FOR_REPLY.format(moment=MOMENT)
OPENING_REASON = "A calm Opening: carry the Due Journey on."


def lead_aim(**fields: Any) -> dict[str, Any]:
    """A Lead's Learning Aim as the Casual Planner writes it."""
    return {
        "aim": AIM,
        "from": "conversation",
        "status": "learning",
        "purpose": "lead",
        "moment": MOMENT,
        **fields,
    }


def share_the_moment(world: World, **plan: Any) -> str:
    """Send Fauziah's opening line, with a plan that sets the Lead."""
    return chat(world, OPENING_LINE, learning_aim=lead_aim(), **plan)


def plans(world: World) -> list[dict[str, Any]]:
    """Every saved Casual Plan form, oldest first."""
    return [
        row["form"]
        for row in rows(world, "SELECT form FROM casual_plans ORDER BY position")
    ]


def plan_shapes(world: World) -> list[dict[str, Any]]:
    """The shape of every Casual Planner call that has one, oldest first."""
    return [
        row["casual_plan_shape"]
        for row in rows(
            world,
            "SELECT casual_plan_shape FROM model_calls "
            "WHERE casual_plan_shape IS NOT NULL ORDER BY position",
        )
    ]


def leads(world: World) -> list[dict[str, Any]]:
    """Every saved Lead Curiosity, oldest first."""
    return rows(
        world, "SELECT * FROM curiosities WHERE purpose = 'lead' ORDER BY position"
    )


def store_lead(world: World) -> UUID:
    """Save a waiting Lead Curiosity, carried over from an earlier chat."""
    lead = replace(
        a_curiosity(world, LEAD_QUESTION, goal=LEAD_GOAL),
        aim=CuriosityAim.LEARNING_AIM,
        purpose=CuriosityPurpose.LEAD,
        life_area=None,
        moment=MOMENT,
    )
    store(world, lead)
    return lead.id


def planner_calls(world: World) -> int:
    """How many Casual Planner calls were made so far."""
    return len(world.chat_model.casual_planner_calls)


def test_fauziahs_chat_sets_a_lead_and_the_next_reply_asks_for_another_occasion(
    world: World,
) -> None:
    share_the_moment(world)

    first = plans(world)[-1]
    assert first["learning_aim"]["purpose"] == "lead"
    assert first["learning_aim"]["moment"] == MOMENT
    assert first["lead_choice"] == "not_asked"
    assert LEAD_ASK not in reply_told(world)

    planner_saw = chat(world, "yeah", learning_aim=lead_aim(), lead="ask")

    assert LEAD_OPEN in planner_saw
    assert LEAD_MAY_STILL_WAIT in planner_saw
    assert LEAD_FROM_EARLIER_CHAT not in planner_saw
    assert plans(world)[-1]["lead_choice"] == "ask"
    assert LEAD_ASK in reply_told(world)
    shape = plan_shapes(world)[-1]
    assert (shape["lead"], shape["learning_aim"]["purpose"]) == ("ask", "lead")
    assert shape["lead_held_back_without_reason"] is False


def test_the_reply_that_sets_the_lead_may_ask_at_once(world: World) -> None:
    share_the_moment(world, lead="ask")

    assert LEAD_ASK in reply_told(world)

    planner_saw = chat(world, "mostly them I think", learning_aim=lead_aim())

    assert LEAD_ASKED_FOR_CASUAL_PLANNER.format(moment=MOMENT) in planner_saw
    assert plans(world)[-1]["lead_choice"] is None
    assert LEAD_ASK not in reply_told(world)


def test_with_no_opening_for_two_replies_zeph_bridges_back(world: World) -> None:
    share_the_moment(world)
    chat(world, "anyway, dinner's burning", learning_aim=lead_aim())
    assert plans(world)[-1]["lead_choice"] == "not_asked"

    planner_saw = chat(world, "saved it", learning_aim=lead_aim(), lead="ask")

    assert LEAD_MUST_BE_ASKED_NOW in planner_saw
    told = reply_told(world)
    assert LEAD_ASK in told
    assert "Can I go back to something you said earlier" in told


def test_mid_story_the_lead_waits_and_the_planner_is_not_asked_again(
    world: World,
) -> None:
    share_the_moment(world)
    chat(world, "and then at the wedding", learning_aim=lead_aim(), lead="mid_story")
    calls_before = planner_calls(world)

    chat(world, "she didn't even look at me", learning_aim=lead_aim(), lead="mid_story")

    assert planner_calls(world) == calls_before + 1
    last = plans(world)[-1]
    assert last["lead_choice"] == "mid_story"
    assert last["lead_held_back_without_reason"] is False
    assert LEAD_ASK not in reply_told(world)


def test_a_story_that_already_gave_another_occasion_is_reflected_not_asked(
    world: World,
) -> None:
    share_the_moment(world)

    chat(
        world,
        "my friends weren't there either when I was in hospital",
        learning_aim=lead_aim(learned_so_far=["friends absent when in hospital"]),
        lead="reflect",
    )

    told = reply_told(world)
    assert LEAD_REFLECT_FOR_REPLY.format(moment=MOMENT) in told
    assert LEAD_ASK not in told
    assert plans(world)[-1]["lead_choice"] == "reflect"


def test_a_hold_back_with_no_reason_is_retried_then_logged(
    world: World, caplog: pytest.LogCaptureFixture
) -> None:
    share_the_moment(world)
    chat(world, "haha yeah", learning_aim=lead_aim())
    calls_before = planner_calls(world)
    world.chat_model.script_casual_planner(
        casual_planner_answer(learning_aim=lead_aim(), guidance="Keep it light.")
    )

    with caplog.at_level(logging.WARNING):
        chat(world, "for sure", learning_aim=lead_aim(), lead="keep it light")

    assert planner_calls(world) == calls_before + 2
    retry = world.chat_model.casual_planner_calls[-1].history[0].text
    assert LEAD_ASK_ONCE_MORE_NOTE in retry
    last = plans(world)[-1]
    assert last["lead_choice"] == "not_asked"
    assert last["lead_held_back_without_reason"] is True
    assert plan_shapes(world)[-1]["lead_held_back_without_reason"] is True
    assert LEAD_HELD_BACK_WITHOUT_VALID_REASON in caplog.text
    assert LEAD_ASK not in reply_told(world)


def test_a_retry_that_asks_is_used(world: World) -> None:
    share_the_moment(world)
    chat(world, "haha yeah", learning_aim=lead_aim())
    world.chat_model.script_casual_planner(
        casual_planner_answer(learning_aim=lead_aim(), guidance="Keep it light.")
    )

    chat(world, "for sure", learning_aim=lead_aim(), lead="ask")

    last = plans(world)[-1]
    assert last["lead_choice"] == "ask"
    assert last["lead_held_back_without_reason"] is False
    assert LEAD_ASK in reply_told(world)


def test_a_brush_off_closes_the_lead_and_no_curiosity_is_saved(world: World) -> None:
    share_the_moment(world, lead="ask")

    chat(
        world,
        "I'd rather not get into it",
        learning_aim=lead_aim(),
        lead="asked_to_stop",
    )

    aim = plans(world)[-1]["learning_aim"]
    assert (aim["status"], aim["changed_because"]) == ("set_aside", "brushed_off")
    assert LEAD_ASK not in reply_told(world)

    planner_saw = chat(world, "so what's new with you")

    assert LEAD_CLOSED_FOR_CASUAL_PLANNER.format(moment=MOMENT) in planner_saw
    end_chat(world)
    assert leads(world) == []


def test_a_lead_not_found_is_saved_as_a_lead_curiosity_with_its_moment(
    world: World,
) -> None:
    share_the_moment(world, lead="ask")
    chat(world, "gtg, talk later", learning_aim=lead_aim())

    end_chat(
        world,
        {"learning_aim": 1, "ask": LEAD_QUESTION, "why": "It matters to her."},
    )

    [lead] = leads(world)
    assert (lead["question"], lead["moment"]) == (LEAD_QUESTION, MOMENT)
    assert (lead["state"], lead["goal"]) == ("waiting", LEAD_GOAL)
    assert (lead["not_before"], lead["times_raised"]) == (None, 0)
    assert lead["promised"] is False
    assert lead["lead_chat_day"] == date(2026, 11, 11)


def test_the_keeping_model_is_told_which_aim_is_a_lead(world: World) -> None:
    share_the_moment(world)

    end_chat(world)

    shown = world.chat_model.curiosity_keeping_calls[-1].history[0].text
    assert f"a Lead: {MOMENT}" in shown
    [lead] = leads(world)
    assert (lead["question"], lead["moment"]) == (AIM, MOMENT)


def test_the_next_chat_raises_the_lead_before_the_due_journey(world: World) -> None:
    due_id = two_unstarted_journeys(world)
    store_lead(world)
    world.chat_model.script_director(
        director_answer("understand", number_of(world, due_id), OPENING_REASON)
    )

    planner_saw = chat(world, "morning!", learning_aim=lead_aim(), lead="ask")

    shown = director_sees(world)
    assert f'A Lead is waiting: "{MOMENT}"' in shown
    assert DUE_NOTE not in journey_line(shown, PULL_BACK_NAME)
    record = directions(world)[-1]
    assert (record["direction"], record["journey_id"]) == ("casual", None)
    assert record["reason"] == LEAD_FIRST_REASON
    assert record["due_journey_id"] is None
    assert LEAD_OPEN.replace(":", f"{LEAD_FROM_EARLIER_CHAT}:", 1) in planner_saw
    told = reply_told(world)
    assert LEAD_CARRIED in told
    assert LEAD_QUESTION in told
    lead = stored(world, LEAD_QUESTION)
    assert (lead["state"], lead["times_raised"]) == ("raised", 1)
    aim = plans(world)[-1]["learning_aim"]
    assert (aim["source"], aim["curiosity_id"]) == ("curiosity", str(lead["id"]))


def test_once_the_lead_is_asked_the_due_journey_may_be_taken(world: World) -> None:
    due_id = two_unstarted_journeys(world)
    store_lead(world)
    chat(world, "morning!", learning_aim=lead_aim(), lead="ask")
    world.chat_model.script_director(
        director_answer("understand", number_of(world, due_id), OPENING_REASON)
    )
    world.chat_model.script_understand_stage_planner(stage_plan_answer())

    world.clock.advance(timedelta(minutes=1))
    chat(world, "not really, just them")

    shown = director_sees(world)
    assert "A Lead is waiting" not in shown
    assert DUE_NOTE in journey_line(shown, PULL_BACK_NAME)
    assert directions(world)[-1]["direction"] == "understand"


def test_a_carried_lead_not_asked_by_the_second_reply_is_sent_back_once(
    world: World,
) -> None:
    store_lead(world)
    chat(world, "morning!")
    assert plans(world)[-1]["lead_choice"] == "not_asked"
    calls_before = planner_calls(world)
    world.chat_model.script_casual_planner(casual_planner_answer())

    planner_saw = chat(world, "haha yeah", lead="ask")

    assert planner_calls(world) == calls_before + 2
    assert LEAD_ASK_ONCE_MORE_NOTE in planner_saw
    assert LEAD_CARRIED in reply_told(world)
    assert stored(world, LEAD_QUESTION)["state"] == "raised"


def test_a_lead_unanswered_in_two_chats_is_dropped(world: World) -> None:
    store_lead(world)

    chat(world, "morning!", lead="ask")
    end_chat(world)

    lead = stored(world, LEAD_QUESTION)
    assert (lead["state"], lead["times_raised"]) == ("waiting", 1)
    assert lead["not_before"] is None

    world.clock.advance(timedelta(days=1))
    chat(world, "hey", lead="ask")
    assert LEAD_CARRIED in reply_told(world)
    end_chat(world)

    lead = stored(world, LEAD_QUESTION)
    assert (lead["state"], lead["times_raised"]) == ("closed", 2)

    world.clock.advance(timedelta(days=1))
    assert "A Lead is open" not in chat(world, "hi again")


def test_a_brush_off_of_a_carried_lead_closes_it(world: World) -> None:
    store_lead(world)

    chat(world, "morning. please don't ask about my family", lead="asked_to_stop")

    assert LEAD_CARRIED not in reply_told(world)
    lead = stored(world, LEAD_QUESTION)
    assert (lead["state"], lead["reaction"]) == ("raised", "brushed_off")

    end_chat(world)

    assert stored(world, LEAD_QUESTION)["state"] == "closed"


def test_a_carried_lead_called_learned_waits_until_code_counts_two_occasions(
    world: World,
) -> None:
    """Since issue 06 code's count of Occasions decides, not the keeping model."""
    store_lead(world)
    chat(world, "morning!", lead="ask")
    chat(world, "my friends too, when I was in hospital", curiosity_taken="engaged")

    end_chat(world, {"curiosity": 1, "reaction": "engaged", "outcome": "learned"})

    lead = stored(world, LEAD_QUESTION)
    assert (lead["state"], lead["outcome"]) == ("waiting", None)


def test_a_strong_moment_during_a_stage_reply_goes_casual_and_sets_the_lead(
    world: World,
) -> None:
    at_explore_together(world)
    say(world, "about that thing with Dave", stage_plan_answer("Ask about Dave."))
    assert directions(world)[-1]["direction"] == "understand"
    world.chat_model.script_director(
        director_answer(
            "casual",
            None,
            "A strong new moment: not about the Journey.",
            leave_reason="strong_new_moment",
        )
    )

    share_the_moment(world)

    record = directions(world)[-1]
    assert (record["direction"], record["drifted"]) == ("casual", False)
    assert plans(world)[-1]["learning_aim"]["purpose"] == "lead"

    world.chat_model.script_director(director_answer("understand", 1, OPENING_REASON))
    chat(world, "yeah", learning_aim=lead_aim(), lead="ask")

    assert f'A Lead is waiting: "{MOMENT}"' in director_sees(world)
    record = directions(world)[-1]
    assert (record["direction"], record["reason"]) == ("casual", LEAD_FIRST_REASON)
    assert LEAD_ASK in reply_told(world)


def test_a_stage_planner_may_hold_its_journey_back_for_a_lead(world: World) -> None:
    _, journey_id = at_explore_together(world)
    say(world, "about that thing with Dave", stage_plan_answer("Ask about Dave."))
    assert "A Lead is waiting" not in planner_sees(world)
    store_lead(world)
    world.chat_model.script_casual_planner(casual_planner_answer(lead="ask"))

    say(
        world,
        "yeah, that's it really",
        stage_plan_answer("Hold this.", lead_move=None, not_now_reason="lead_first"),
    )

    assert f'A Lead is waiting: "{MOMENT}"' in planner_sees(world)
    turn = latest_turn(world)
    assert turn.index("understand_stage_planner") < turn.index("casual_planner")
    assert turn.count("understand_stage_planner") == 1
    record = directions(world)[-1]
    assert record["direction"] == "casual"
    assert record["held_journey_id"] == journey_id
    assert "lead_first" in str(record["reason"])
    assert LEAD_CARRIED in reply_told(world)


def test_lead_first_with_no_lead_waiting_counts_as_no_reason(world: World) -> None:
    at_explore_together(world)
    say(world, "about that thing with Dave", stage_plan_answer("Ask about Dave."))
    world.chat_model.script_understand_stage_planner(
        stage_plan_answer("Hold this.", lead_move=None, not_now_reason="lead_first")
    )

    say(
        world, "yeah, that's it really", stage_plan_answer("Ask when it last happened.")
    )

    assert latest_turn(world).count("understand_stage_planner") == 2
    assert directions(world)[-1]["direction"] == "understand"


def test_only_one_lead_per_chat(world: World) -> None:
    share_the_moment(world, lead="ask")
    chat(world, "drop it please", learning_aim=lead_aim(), lead="asked_to_stop")

    chat(
        world,
        "my boss took credit again and I just smiled. I hate that I do that",
        learning_aim=lead_aim(aim="the boss moment", moment="boss → she smiles"),
        lead="ask",
    )

    last = plans(world)[-1]
    assert last["learning_aim"]["purpose"] == "natural_chat"
    assert last["lead_choice"] is None
    assert "They shared a moment that matters" not in reply_told(world)
    end_chat(world)
    assert leads(world) == []


def test_no_lead_when_a_pattern_zeph_knows_covers_the_moment(world: World) -> None:
    two_unstarted_journeys(world)
    [first_pattern, *_] = rows(world, "SELECT * FROM patterns ORDER BY created_at")

    planner_saw = share_the_moment_covered_by(world, 1)

    assert PATTERNS_FOR_CASUAL_PLANNER in planner_saw
    assert first_pattern["situation"] in planner_saw
    last = plans(world)[-1]
    assert last["learning_aim"]["purpose"] == "natural_chat"
    assert last["lead_choice"] is None
    end_chat(world)
    assert leads(world) == []


def share_the_moment_covered_by(world: World, pattern_number: int) -> str:
    """Send the opening line with a plan that says a listed Pattern covers it."""
    return chat(
        world,
        OPENING_LINE,
        learning_aim=lead_aim(covered_by_pattern=pattern_number),
        lead="ask",
    )


def test_no_lead_is_asked_while_overwhelmed_and_it_is_kept_as_waiting(
    world: World,
) -> None:
    world.chat_model.script_understanding(
        understanding_answer(mood="desperate", intensity="high", distress="overwhelmed")
    )

    planner_saw = share_the_moment(world, lead="ask")

    assert PATTERNS_FOR_CASUAL_PLANNER not in planner_saw
    assert plans(world)[-1]["lead_choice"] == "overwhelmed"
    assert "They shared a moment that matters" not in reply_told(world)

    end_chat(world)

    [lead] = leads(world)
    assert (lead["state"], lead["moment"]) == ("waiting", MOMENT)


def test_calm_again_the_held_lead_is_asked(world: World) -> None:
    world.chat_model.script_understanding(
        understanding_answer(mood="desperate", intensity="high", distress="overwhelmed")
    )
    share_the_moment(world)

    planner_saw = chat(world, "ok. I'm calmer now", learning_aim=lead_aim(), lead="ask")

    assert LEAD_OPEN in planner_saw
    assert LEAD_ASK in reply_told(world)


def test_a_promised_topic_takes_the_chats_one_push_and_the_lead_waits(
    world: World,
) -> None:
    two_unstarted_journeys(world)
    store_lead(world)
    store_promised_topic(world)

    planner_saw = chat(world, "morning!", lead="ask")

    assert "A Lead is waiting" not in director_sees(world)
    assert LEAD_WAITS_FOR_PROMISED_TOPIC in planner_saw
    assert plans(world)[-1]["lead_choice"] == "promised_topic_first"
    told = reply_told(world)
    assert PROMISED_TOPIC_FOR_REPLY in told
    assert LEAD_CARRIED not in told
    assert stored(world, FAMILY)["state"] == "raised"

    chat(world, "it still hurts", lead="ask", curiosity_taken="engaged")

    assert LEAD_CARRIED not in reply_told(world)
    lead = stored(world, LEAD_QUESTION)
    assert (lead["state"], lead["times_raised"]) == ("waiting", 0)


def test_a_carried_lead_held_for_a_reply_is_still_raised_as_its_curiosity(
    world: World,
) -> None:
    store_lead(world)
    chat(world, "and then guess what", learning_aim=lead_aim(), lead="mid_story")
    aim = plans(world)[-1]["learning_aim"]
    assert aim["source"] == "curiosity"

    planner_saw = chat(world, "so that was that", learning_aim=lead_aim(), lead="ask")

    assert LEAD_FROM_EARLIER_CHAT in planner_saw
    assert LEAD_CARRIED in reply_told(world)
    lead = stored(world, LEAD_QUESTION)
    assert (lead["state"], lead["times_raised"]) == ("raised", 1)
    end_chat(world)
    assert len(leads(world)) == 1


def test_a_carried_lead_never_raised_in_a_chat_is_not_written_twice(
    world: World,
) -> None:
    store_lead(world)
    chat(world, "and then guess what", learning_aim=lead_aim(), lead="mid_story")

    end_chat(world)

    [lead] = leads(world)
    assert (lead["state"], lead["times_raised"]) == ("waiting", 0)


def test_after_a_carried_lead_is_asked_the_planner_is_told_its_moment(
    world: World,
) -> None:
    store_lead(world)
    chat(world, "morning!", lead="ask")

    planner_saw = chat(world, "hmm", curiosity_taken="changed_subject")

    assert LEAD_ASKED_FOR_CASUAL_PLANNER.format(moment=MOMENT) in planner_saw


def test_a_brush_off_said_on_a_reply_with_another_aim_saves_no_curiosity(
    world: World,
) -> None:
    share_the_moment(world, lead="ask")

    chat(world, "I'd rather not get into it", lead="asked_to_stop")
    end_chat(world)

    assert leads(world) == []
