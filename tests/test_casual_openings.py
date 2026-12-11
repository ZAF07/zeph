from datetime import timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient

from companion.core.openings import LIFE_MAP_WAITED_NOTE, TAKE_THE_OPENING_NOTE
from tests.fakes import (
    LEFT_OUT,
    FakeAuthVerifier,
    FakeChatChannel,
    FakeClock,
    FakeScheduler,
    ScriptedChatModel,
    casual_planner_answer,
    understanding_answer,
)
from tests.telegram_helpers import (
    connect_telegram,
    owner_headers,
    send_to_webhook,
    telegram_text_update,
)
from tests.test_curiosities import end_conversation, end_current_conversation
from tests.test_model_call_log import list_traces, open_trace
from tests.test_older_summaries import set_settings

ASK_HIS_ENERGY = "Enjoy the news with them, then ask how his energy has been."
ASK_WHAT_CHANGED = "Say it's a good sign, then ask what they think turned it around."
LIGHT_AND_ASK_NOTHING = "Keep it light and ask nothing."
PANCAKES_AIM = {
    "aim": "understand how Pancakes is doing and how they are coping",
    "from": "conversation",
    "status": "learning",
    "purpose": "natural_chat",
}
WAITED_LONG = "Has waited 3 chats: ask it at the first free Opening."
A_MINUTE = timedelta(minutes=1)


def send(
    client: TestClient,
    chat_model: ScriptedChatModel,
    clock: FakeClock,
    message: str,
    *plans: str,
) -> str:
    """Send a message a minute after the last, with its Casual Plan answers scripted.

    Returns:
        What the reply call was told.
    """
    clock.advance(A_MINUTE)
    chat_model.script_casual_planner(*plans)
    chat_model.script("mm, tell me more")
    send_to_webhook(client, telegram_text_update(message))
    return chat_model.calls[-1].instructions


def logged_opening(client: TestClient, auth_verifier: FakeAuthVerifier) -> str | None:
    """What the log of the newest Message's last Casual Planner call says."""
    admin = owner_headers(client, auth_verifier)
    newest = next(
        trace for trace in list_traces(client, admin) if trace["kind"] == "message"
    )
    calls = open_trace(client, admin, newest["trace_id"])["calls"]
    planner_calls = [call for call in calls if call["step"] == "casual_planner"]
    shape: dict[str, Any] = planner_calls[-1]["casual_plan_shape"]
    return shape["opening"]


def have_a_chat(
    client: TestClient,
    chat_model: ScriptedChatModel,
    clock: FakeClock,
    scheduler: FakeScheduler,
    seeded_settings: dict[str, Any],
    message: str,
) -> None:
    """Start a Conversation a minute later with one message, then let it end."""
    clock.advance(A_MINUTE)
    end_conversation(client, chat_model, clock, scheduler, seeded_settings, message, [])


def planner_calls_for_last_message(chat_model: ScriptedChatModel, before: int) -> int:
    """How many Casual Planner calls were made since a count was taken."""
    return len(chat_model.casual_planner_calls) - before


def test_two_openings_in_a_row_both_ask_toward_the_aim(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    clock: FakeClock,
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)

    first = send(
        client,
        chat_model,
        clock,
        "Pancakes ate all his food today!",
        casual_planner_answer(
            guidance=ASK_HIS_ENERGY, learning_aim=PANCAKES_AIM, opening="taken"
        ),
    )
    first_logged = logged_opening(client, auth_verifier)
    second = send(
        client,
        chat_model,
        clock,
        "Better, he's following me around again.",
        casual_planner_answer(
            guidance=ASK_WHAT_CHANGED, learning_aim=PANCAKES_AIM, opening="taken"
        ),
    )

    assert ASK_HIS_ENERGY in first
    assert ASK_WHAT_CHANGED in second
    assert (first_logged, logged_opening(client, auth_verifier)) == ("taken", "taken")
    assert len(chat_model.casual_planner_calls) == 2


def test_a_plan_that_holds_back_at_the_second_opening_is_asked_again_and_asks(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    clock: FakeClock,
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)
    send(
        client,
        chat_model,
        clock,
        "Pancakes ate all his food today!",
        casual_planner_answer(guidance=ASK_HIS_ENERGY, opening="taken"),
    )

    second = send(
        client,
        chat_model,
        clock,
        "Better, he's following me around again.",
        casual_planner_answer(guidance=LIGHT_AND_ASK_NOTHING, opening="light_mood"),
        casual_planner_answer(guidance=ASK_WHAT_CHANGED, opening="taken"),
    )

    asked_again = chat_model.casual_planner_calls[-1].history[0].text
    assert asked_again.endswith(TAKE_THE_OPENING_NOTE)
    assert ASK_WHAT_CHANGED in second
    assert LIGHT_AND_ASK_NOTHING not in second
    assert logged_opening(client, auth_verifier) == "taken"


def test_a_mid_story_message_gets_no_aim_question_and_no_second_ask(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    clock: FakeClock,
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)

    told = send(
        client,
        chat_model,
        clock,
        "so I got to the vet and you won't believe what happened next",
        casual_planner_answer(
            guidance="Let them finish the story.", opening="mid_story"
        ),
    )

    assert "Let them finish the story." in told
    assert logged_opening(client, auth_verifier) == "mid_story"
    assert len(chat_model.casual_planner_calls) == 1


@pytest.mark.parametrize("reason", ["asked_to_stop", "urgent_new_topic", "leaving"])
def test_a_listed_reason_is_used_as_it_is_and_logged(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    clock: FakeClock,
    reason: str,
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)

    send(
        client,
        chat_model,
        clock,
        "can we not do this today",
        casual_planner_answer(opening=reason),
    )

    assert logged_opening(client, auth_verifier) == reason
    assert len(chat_model.casual_planner_calls) == 1


def test_a_plan_that_still_holds_back_is_logged_as_held_back_without_a_valid_reason(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    clock: FakeClock,
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)

    told = send(
        client,
        chat_model,
        clock,
        "For sure man",
        casual_planner_answer(guidance=LIGHT_AND_ASK_NOTHING, opening="late_night"),
        casual_planner_answer(guidance=LIGHT_AND_ASK_NOTHING, opening=None),
    )

    assert LIGHT_AND_ASK_NOTHING in told
    assert logged_opening(client, auth_verifier) == "held_back_without_valid_reason"
    assert len(chat_model.casual_planner_calls) == 2
    assert chat_channel.sent[-1].text == "mm, tell me more"


def test_overwhelmed_is_a_reason_only_when_the_understanding_says_so(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    clock: FakeClock,
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)

    chat_model.script_understanding(understanding_answer(distress="none"))
    send(
        client,
        chat_model,
        clock,
        "One hundred percent",
        casual_planner_answer(opening="overwhelmed"),
        casual_planner_answer(guidance=ASK_WHAT_CHANGED, opening="taken"),
    )
    calm_calls = len(chat_model.casual_planner_calls)
    calm_logged = logged_opening(client, auth_verifier)
    chat_model.script_understanding(understanding_answer(distress="overwhelmed"))
    send(
        client,
        chat_model,
        clock,
        "I can't, this is too much",
        casual_planner_answer(need="Be heard", opening="overwhelmed"),
    )

    assert (calm_calls, calm_logged) == (2, "taken")
    assert planner_calls_for_last_message(chat_model, calm_calls) == 1
    assert logged_opening(client, auth_verifier) == "overwhelmed"


def test_a_plan_that_leaves_the_opening_out_is_asked_again(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    clock: FakeClock,
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)

    told = send(
        client,
        chat_model,
        clock,
        "hey",
        casual_planner_answer(guidance=LIGHT_AND_ASK_NOTHING, opening=LEFT_OUT),
        casual_planner_answer(guidance=ASK_WHAT_CHANGED, opening="taken"),
    )

    assert (
        chat_model.casual_planner_calls[-1]
        .history[0]
        .text.endswith(TAKE_THE_OPENING_NOTE)
    )
    assert ASK_WHAT_CHANGED in told
    assert logged_opening(client, auth_verifier) == "taken"


def test_an_admins_prompt_without_the_opening_field_is_used_as_it_is(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    clock: FakeClock,
    seeded_settings: dict[str, Any],
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)
    without_the_field = seeded_settings["casual_planner_prompt"].replace(
        '"opening"', "the opening"
    )
    set_settings(client, auth_verifier, {"casual_planner_prompt": without_the_field})
    chat_model.casual_planner_prompt = without_the_field

    send(client, chat_model, clock, "hey", casual_planner_answer(opening=LEFT_OUT))

    assert logged_opening(client, auth_verifier) is None
    assert len(chat_model.casual_planner_calls) == 1


def test_while_they_are_overwhelmed_the_log_never_says_the_opening_was_taken(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    clock: FakeClock,
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)
    chat_model.script_understanding(understanding_answer(distress="overwhelmed"))

    send(
        client,
        chat_model,
        clock,
        "I can't stop crying, it's too much",
        casual_planner_answer(need="Be heard", opening="taken"),
    )

    assert logged_opening(client, auth_verifier) == "overwhelmed"
    assert len(chat_model.casual_planner_calls) == 1


def test_a_life_map_curiosity_that_waited_three_chats_gets_the_first_free_opening(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    clock: FakeClock,
    scheduler: FakeScheduler,
    seeded_settings: dict[str, Any],
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)
    for chat in ("long day", "one", "two"):
        have_a_chat(client, chat_model, clock, scheduler, seeded_settings, chat)
    send(client, chat_model, clock, "third chat", casual_planner_answer(opening="busy"))
    third_chat_saw = chat_model.casual_planner_calls[-1].history[0].text
    end_current_conversation(chat_model, clock, scheduler, seeded_settings, [])

    told = send(
        client,
        chat_model,
        clock,
        "haha yeah",
        casual_planner_answer(guidance=ASK_WHAT_CHANGED, opening="taken"),
        casual_planner_answer(
            guidance="Ask how things are at home these days.",
            bring_up=[{"curiosity": 1, "how": "weave"}],
            opening="taken",
        ),
    )

    first_ask, second_ask = (
        call.history[0].text for call in chat_model.casual_planner_calls[-2:]
    )
    assert WAITED_LONG not in third_chat_saw
    assert "[1] What would they tell you about this part of their life" in first_ask
    assert WAITED_LONG in first_ask
    assert second_ask.endswith(LIFE_MAP_WAITED_NOTE.format(number=1, chats=3))
    assert "What would they tell you about this part of their life" in told
    assert logged_opening(client, auth_verifier) == "taken"


def test_a_life_map_curiosity_that_waited_long_still_waits_mid_story(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    clock: FakeClock,
    scheduler: FakeScheduler,
    seeded_settings: dict[str, Any],
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)
    for chat in ("long day", "one", "two", "three"):
        have_a_chat(client, chat_model, clock, scheduler, seeded_settings, chat)

    send(
        client,
        chat_model,
        clock,
        "and then the car just stopped, in the middle of the road",
        casual_planner_answer(opening="mid_story"),
    )

    saw = chat_model.casual_planner_calls[-1].history[0].text
    assert WAITED_LONG in saw
    assert not saw.endswith(LIFE_MAP_WAITED_NOTE.format(number=1, chats=3))
    assert logged_opening(client, auth_verifier) == "mid_story"
