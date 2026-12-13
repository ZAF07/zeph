import json
from datetime import timedelta
from typing import Any

from sqlalchemy import text

from companion.core.direction_rules import CHECK_IN_REASON
from companion.core.due_journey_check_ins import EXPLORE_CHECK_IN
from companion.core.models import JourneyStepName, JourneyStepStatus
from tests.fakes import (
    FakeChatChannel,
    director_answer,
    stage_plan_answer,
    understanding_answer,
)
from tests.telegram_helpers import (
    TELEGRAM_CHAT_ID,
    auth_headers,
    owner_headers,
    send_to_webhook,
    telegram_text_update,
)
from tests.test_check_in_now import check_in_now
from tests.test_check_in_sending import send_answer
from tests.test_conversation import set_platform_setting
from tests.test_conversation_director import directions, director_sees
from tests.test_formulation_sharing import PLEASING_HYPOTHESIS
from tests.test_journey_follow_ups import onboard
from tests.test_journey_manager import (
    PULL_BACK_HYPOTHESIS,
    PULL_BACK_NAME,
    YES_NAME,
    chat,
    number_of,
    two_unstarted_journeys,
)
from tests.test_journeys import (
    MEANING_AIM,
    World,
    end_now,
    invited,
    journey_steps,
    rows,
    take_step,
    world,
)
from tests.test_understand_stage_planner import step_status, stored_journey

__all__ = ["world"]

DUE_JOURNEY_KIND = "Picking up where we left off"
EXPLORE_MESSAGE = "hey! how did things land with your sister in the end?"
INVITATION_MESSAGE = (
    "been thinking about that saying-yes thing. want to look at where it "
    "shows up for you? now or another day works"
)


def journey_answer(message: str) -> str:
    """The Check-in model's answer sending the Due Journey Kind."""
    return send_answer(message, kind=DUE_JOURNEY_KIND)


def check_in_due(world: World, answer: str | None = None) -> None:
    """Make the User's Check-in due now and run the scheduler once.

    Args:
        world: The running app.
        answer: The Check-in model's answer to script; None for none.
    """
    world.clock.advance(timedelta(minutes=1))
    with world.engine.begin() as connection:
        connection.execute(
            text(
                "UPDATE users SET check_in_next_due_at = :due "
                "WHERE auth_id = 'user_maya'"
            ),
            {"due": world.clock.now()},
        )
    if answer is not None:
        world.chat_model.script(answer)
    world.scheduler.tick()


def check_in_model_calls(world: World) -> list[str]:
    """What each Check-in model call was given, oldest first."""
    return [
        call.history[0].text
        for call in world.chat_model.calls
        if call.history and "Check-in Kinds you may choose from" in call.history[0].text
    ]


def offered_kinds(told: str) -> str:
    """The Kinds part of what the Check-in model was told."""
    return told.split("\n\n", 1)[0]


def stored_check_ins(world: World) -> list[dict[str, Any]]:
    """Every stored Check-in, oldest first."""
    return rows(world, "SELECT * FROM check_ins ORDER BY decided_at")


def journey_asks(world: World) -> list[dict[str, Any]]:
    """Every stored Journey ask, oldest first."""
    return rows(world, "SELECT * FROM journey_asks ORDER BY asked_at")


def test_a_due_understand_journey_gets_an_explore_check_in_and_the_reply_starts_it(
    world: World, chat_channel: FakeChatChannel
) -> None:
    onboard(world, check_ins_enabled=True)
    due_id = two_unstarted_journeys(world)

    check_in_due(world, journey_answer(EXPLORE_MESSAGE))

    [told] = check_in_model_calls(world)
    assert f"- {DUE_JOURNEY_KIND}: " in offered_kinds(told)
    assert f"start or carry on: {PULL_BACK_NAME} (understand)" in told
    assert EXPLORE_CHECK_IN in told
    assert PULL_BACK_HYPOTHESIS not in told
    assert PLEASING_HYPOTHESIS not in told
    assert EXPLORE_MESSAGE in chat_channel.texts_sent_to(TELEGRAM_CHAT_ID)
    [check_in] = stored_check_ins(world)
    assert check_in["journey_id"] == due_id

    world.clock.advance(timedelta(hours=1))
    chat(
        world,
        "she called back actually, it was fine. I kept busy till she did",
        director_answer(
            "understand", number_of(world, due_id), "Their reply to the Check-in."
        ),
        stage_plan_answer("Ask what keeping busy was like while she was quiet."),
    )

    first, reply = directions(world)
    assert (first["direction"], first["journey_id"], first["reason"]) == (
        "understand",
        due_id,
        CHECK_IN_REASON,
    )
    assert (reply["direction"], reply["journey_id"]) == ("understand", due_id)
    assert "set by the Check-in Zeph sent on this Due Journey" in director_sees(world)
    assert step_status(stored_journey(world, due_id), JourneyStepName.GET_CONTEXT) == (
        JourneyStepStatus.IN_PROGRESS
    )
    [ask] = journey_asks(world)
    assert (ask["raised_by"], ask["starts_journey"]) == ("zeph", True)


def test_a_due_reflect_journey_gets_the_invitation_and_now_starts_meaning(
    world: World,
) -> None:
    onboard(world, check_ins_enabled=True)
    invited(world)

    check_in_due(world, journey_answer(INVITATION_MESSAGE))

    told = check_in_model_calls(world)[-1]
    assert "(reflect)" in told
    assert "your message invites them to look at what this possible reason" in told
    world.clock.advance(timedelta(hours=1))
    shown = take_step(
        world,
        "yeah ok, let's do it now",
        stage_plan_answer(MEANING_AIM, starts_now=True),
    )

    assert INVITATION_MESSAGE in shown
    first, reply = directions(world)[-2:]
    assert (first["direction"], first["reason"]) == ("reflect", CHECK_IN_REASON)
    assert reply["direction"] == "reflect"
    assert journey_steps(world)["meaning"]["status"] == "in_progress"
    [ask] = journey_asks(world)
    assert (ask["raised_by"], ask["starts_journey"]) == ("zeph", True)


def test_a_no_to_the_check_in_goes_casual_and_is_judged_at_the_end(
    world: World,
) -> None:
    onboard(world, check_ins_enabled=True)
    invited(world)
    check_in_due(world, journey_answer(INVITATION_MESSAGE))
    world.clock.advance(timedelta(hours=1))

    world.chat_model.script_director(
        director_answer(
            "casual", None, "They said no to the invitation.", leave_reason="said_no"
        )
    )
    world.chat_model.script("fair enough!")
    send_to_webhook(
        world.client, telegram_text_update("no thanks, I'd rather not look at that")
    )
    end_now(world, {"item": 1, "answer": "no", "time": None, "outcome": None})

    assert directions(world)[-1]["direction"] == "casual"
    judged = world.chat_model.journey_judging_calls[-1].history[0].text
    assert "[1] Stage invitation: start Reflect" in judged
    [journey] = rows(world, "SELECT status, no_count FROM journeys")
    assert (journey["status"], journey["no_count"]) == ("paused", 1)


def test_no_due_journey_check_in_while_their_latest_state_is_overwhelmed(
    world: World,
) -> None:
    onboard(world, check_ins_enabled=True)
    two_unstarted_journeys(world)
    world.chat_model.script_understanding(
        understanding_answer(mood="desperate", intensity="high", distress="overwhelmed")
    )
    chat(world, "I can't cope today")
    end_now(world)

    check_in_due(world, send_answer("thinking of you, how are you holding up?"))

    told = check_in_model_calls(world)[-1]
    assert DUE_JOURNEY_KIND not in offered_kinds(told)


def test_no_check_in_at_all_with_check_ins_off_or_during_a_pause(
    world: World, chat_channel: FakeChatChannel
) -> None:
    onboard(world, check_ins_enabled=False)
    two_unstarted_journeys(world)

    check_in_due(world)

    assert check_in_model_calls(world) == []
    headers = auth_headers(world.auth_verifier, "user_maya")
    world.client.patch(
        "/api/check-ins", json={"enabled": True}, headers=headers
    ).raise_for_status()
    world.client.put(
        "/api/check-ins/pause", json={"length": "week"}, headers=headers
    ).raise_for_status()

    check_in_due(world)

    assert check_in_model_calls(world) == []
    assert chat_channel.texts_sent_to(TELEGRAM_CHAT_ID) == []
    assert stored_check_ins(world) == []


def test_a_check_in_now_never_offers_the_due_journey_kind(world: World) -> None:
    onboard(world, check_ins_enabled=True)
    two_unstarted_journeys(world)
    admin = owner_headers(world.client, world.auth_verifier)
    [maya] = rows(world, "SELECT id FROM users WHERE auth_id = 'user_maya'")
    check_in_now(world.client, admin, [maya["id"]])
    world.chat_model.script(send_answer("hey, how's your week?"))

    world.scheduler.tick()

    told = check_in_model_calls(world)[-1]
    assert DUE_JOURNEY_KIND not in offered_kinds(told)


def test_a_check_in_start_fills_the_weekly_cap_and_carrying_on_still_goes_out(
    world: World,
) -> None:
    onboard(world, check_ins_enabled=True)
    set_platform_setting(world.engine, "journey_asks_per_week", 1)
    due_id = two_unstarted_journeys(world)
    check_in_due(world, journey_answer(EXPLORE_MESSAGE))
    world.clock.advance(timedelta(hours=1))
    chat(
        world,
        "it was fine in the end",
        director_answer("understand", 1, "Their reply; the cap lists it alone."),
        stage_plan_answer("Ask what it was like waiting."),
    )
    assert directions(world)[-1]["journey_id"] == due_id
    end_now(world)

    check_in_due(world, send_answer("hey, how's your week going?"))

    told = check_in_model_calls(world)[-1]
    assert DUE_JOURNEY_KIND in offered_kinds(told)
    assert f"start or carry on: {PULL_BACK_NAME} (understand)" in told
    assert YES_NAME not in told
    starts = [ask for ask in journey_asks(world) if ask["starts_journey"]]
    assert len(starts) == 1


def test_an_unanswered_check_in_start_counts_toward_the_weekly_cap(
    world: World,
) -> None:
    onboard(world, check_ins_enabled=True)
    set_platform_setting(world.engine, "journey_asks_per_week", 1)
    two_unstarted_journeys(world)
    check_in_due(world, journey_answer(EXPLORE_MESSAGE))

    world.clock.advance(timedelta(days=1))
    check_in_due(world, send_answer("hey, how's your week going?"))

    [first, _] = stored_check_ins(world)
    assert first["starts_journey"] is True
    told = check_in_model_calls(world)[-1]
    assert DUE_JOURNEY_KIND not in offered_kinds(told)


def test_a_reply_after_the_journey_started_resting_starts_casual(
    world: World,
) -> None:
    onboard(world, check_ins_enabled=True)
    due_id = two_unstarted_journeys(world)
    check_in_due(world, journey_answer(EXPLORE_MESSAGE))
    with world.engine.begin() as connection:
        connection.execute(
            text(
                "UPDATE journeys SET status = 'paused', no_count = 1, "
                "pause_until = :until WHERE id = :id"
            ),
            {"id": due_id, "until": world.clock.now() + timedelta(days=7)},
        )
    world.clock.advance(timedelta(hours=1))

    chat(world, "all fine thanks", director_answer("casual", None, "Chatting."))

    assert CHECK_IN_REASON not in [record["reason"] for record in directions(world)]
    assert journey_asks(world) == []


def test_a_due_journey_kind_with_no_due_journey_is_not_offered(world: World) -> None:
    onboard(world, check_ins_enabled=True)

    check_in_due(world, send_answer("hey, how's your week going?"))

    told = check_in_model_calls(world)[-1]
    assert DUE_JOURNEY_KIND not in offered_kinds(told)
    assert json.loads(send_answer("x"))["kind"] in told
