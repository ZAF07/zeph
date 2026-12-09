import json
from datetime import timedelta
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, text

from companion.adapters.postgres.database import migrate, seed_platform_settings
from tests.conftest import SEED_FILE
from tests.fakes import (
    FakeAuthVerifier,
    FakeChatChannel,
    FakeClock,
    FakeScheduler,
    ScriptedChatModel,
)
from tests.telegram_helpers import connect_telegram
from tests.test_check_in_sending import set_up_user_with_check_ins
from tests.test_curiosities import end_current_conversation
from tests.test_curiosity_check_in import check_in_model_saw
from tests.test_curiosity_goals import store_prompts
from tests.test_learning_aim import MONEY_AIM
from tests.test_moves import reply_to
from tests.test_photo_viewing import stored_setting
from tests.test_recent_messages import change_settings
from tests.test_understanding_migrations import downgrade_to

SEED_PROMPTS_BEFORE_0123 = Path(__file__).parent / "seed_prompts_before_0123"

FOLLOW_UP = "A follow-up"
MONEY_AIM_LINE = (
    "Learning aim (learning, from the conversation, for the Life Map: money): "
    "understand their money situation: savings, how long they can last. "
    "Learned so far: about 3 months of savings; mum may help. Still missing: "
    "any debts or fixed costs; whether they'd take any job."
)
CARRIED_OVER_A_BREAK = "Your last learning aim in the previous Conversation: "
CARRIED_BY_THE_CHECK_IN = "The Check-in they are replying to opened with this aim"
SHOWN_TO_THE_CHECK_IN = "What you were trying to understand about them"


def casual_planner_saw(chat_model: ScriptedChatModel) -> str:
    """What the newest Casual Planner call was given."""
    return chat_model.casual_planner_calls[-1].history[0].text


def talk_about_money_then_end(
    client: TestClient,
    chat_model: ScriptedChatModel,
    clock: FakeClock,
    scheduler: FakeScheduler,
    seeded_settings: dict[str, Any],
    learning_aim: dict[str, Any],
) -> None:
    """Have a Conversation whose Casual Planner holds an aim, then let it end."""
    reply_to(client, chat_model, "they cut my salary by 30%", learning_aim=learning_aim)
    end_current_conversation(chat_model, clock, scheduler, seeded_settings, [])


def follow_up_answer(message: str, aim: object = True) -> str:
    """The Check-in model's answer sending a follow-up that may carry the aim."""
    return json.dumps(
        {"decision": "send", "kind": FOLLOW_UP, "message": message, "aim": aim}
    )


def set_up_due_check_in_after_money_talk(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    clock: FakeClock,
    scheduler: FakeScheduler,
    seeded_settings: dict[str, Any],
    learning_aim: dict[str, Any],
) -> None:
    """Talk about money with an aim, end it, and move on to the due Check-in."""
    set_up_user_with_check_ins(client, auth_verifier, chat_channel)
    talk_about_money_then_end(
        client, chat_model, clock, scheduler, seeded_settings, learning_aim
    )
    clock.advance(timedelta(days=1))
    chat_channel.sent.clear()


def carried_aim_ids(engine: Engine) -> list[object]:
    """The Casual Plan each sent Check-in carried the aim of, oldest first."""
    with engine.connect() as connection:
        return list(
            connection.execute(
                text(
                    "SELECT learning_aim_casual_plan_id FROM check_ins "
                    "WHERE outcome = 'sent' ORDER BY decided_at"
                )
            ).scalars()
        )


def test_the_first_casual_planner_after_a_break_sees_the_previous_aim(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    clock: FakeClock,
    scheduler: FakeScheduler,
    seeded_settings: dict[str, Any],
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)
    talk_about_money_then_end(
        client, chat_model, clock, scheduler, seeded_settings, MONEY_AIM
    )
    clock.advance(timedelta(minutes=3))

    reply_to(client, chat_model, "ok back, where were we")

    assert f"{CARRIED_OVER_A_BREAK}{MONEY_AIM_LINE}" in casual_planner_saw(chat_model)


def test_the_previous_aim_is_not_shown_once_out_of_recent_messages(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    clock: FakeClock,
    scheduler: FakeScheduler,
    seeded_settings: dict[str, Any],
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)
    change_settings(client, auth_verifier, {"recent_messages_hours": 2})
    talk_about_money_then_end(
        client, chat_model, clock, scheduler, seeded_settings, MONEY_AIM
    )
    clock.advance(timedelta(hours=3))

    reply_to(client, chat_model, "morning!")

    assert CARRIED_OVER_A_BREAK not in casual_planner_saw(chat_model)


@pytest.mark.parametrize(
    "learning_aim",
    [MONEY_AIM, {**MONEY_AIM, "status": "set_aside"}],
)
def test_the_check_in_model_is_shown_the_last_unfinished_aim(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    clock: FakeClock,
    scheduler: FakeScheduler,
    seeded_settings: dict[str, Any],
    learning_aim: dict[str, Any],
) -> None:
    set_up_due_check_in_after_money_talk(
        client,
        auth_verifier,
        chat_channel,
        chat_model,
        clock,
        scheduler,
        seeded_settings,
        learning_aim,
    )
    chat_model.script(follow_up_answer("hey, how's the money stuff sitting today?"))

    scheduler.tick()

    saw = check_in_model_saw(chat_model)
    assert SHOWN_TO_THE_CHECK_IN in saw
    assert "understand their money situation" in saw
    assert "Still missing: any debts or fixed costs" in saw
    assert '"aim": true' in saw


@pytest.mark.parametrize(
    "learning_aim",
    [
        {**MONEY_AIM, "status": "set_aside", "changed_because": "brushed_off"},
        {**MONEY_AIM, "from": "engaging"},
        {**MONEY_AIM, "status": "learned"},
    ],
)
def test_the_check_in_model_is_not_shown_a_brushed_off_engaging_or_learned_aim(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    clock: FakeClock,
    scheduler: FakeScheduler,
    seeded_settings: dict[str, Any],
    engine: Engine,
    learning_aim: dict[str, Any],
) -> None:
    set_up_due_check_in_after_money_talk(
        client,
        auth_verifier,
        chat_channel,
        chat_model,
        clock,
        scheduler,
        seeded_settings,
        learning_aim,
    )
    chat_model.script(follow_up_answer("hey, how's your week going?"))

    scheduler.tick()

    assert SHOWN_TO_THE_CHECK_IN not in check_in_model_saw(chat_model)
    assert [sent.text for sent in chat_channel.sent] == ["hey, how's your week going?"]
    assert carried_aim_ids(engine) == [None]


def test_a_reply_to_a_check_in_that_carried_the_aim_picks_it_back_up(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    clock: FakeClock,
    scheduler: FakeScheduler,
    seeded_settings: dict[str, Any],
    engine: Engine,
) -> None:
    set_up_due_check_in_after_money_talk(
        client,
        auth_verifier,
        chat_channel,
        chat_model,
        clock,
        scheduler,
        seeded_settings,
        MONEY_AIM,
    )
    chat_model.script(follow_up_answer("hey, how's the money stuff sitting today?"))
    scheduler.tick()
    assert carried_aim_ids(engine)[0] is not None
    clock.advance(timedelta(hours=1))

    reply_to(client, chat_model, "honestly still stressing about it")

    first = casual_planner_saw(chat_model)
    assert f"{CARRIED_BY_THE_CHECK_IN}, to pick back up: {MONEY_AIM_LINE}" in first
    assert CARRIED_OVER_A_BREAK not in first

    reply_to(client, chat_model, "mum said she'd help a bit")

    assert CARRIED_BY_THE_CHECK_IN not in casual_planner_saw(chat_model)


@pytest.mark.parametrize("aim", [False, None, "yes"])
def test_a_check_in_that_did_not_carry_the_aim_links_none(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    clock: FakeClock,
    scheduler: FakeScheduler,
    seeded_settings: dict[str, Any],
    engine: Engine,
    aim: object,
) -> None:
    set_up_due_check_in_after_money_talk(
        client,
        auth_verifier,
        chat_channel,
        chat_model,
        clock,
        scheduler,
        seeded_settings,
        MONEY_AIM,
    )
    chat_model.script(follow_up_answer("hey, how was the weekend?", aim=aim))
    scheduler.tick()
    clock.advance(timedelta(hours=1))

    reply_to(client, chat_model, "pretty chill")

    assert carried_aim_ids(engine) == [None]
    assert CARRIED_BY_THE_CHECK_IN not in casual_planner_saw(chat_model)


def test_the_seeded_check_in_prompt_may_open_with_an_unfinished_aim(
    seeded_settings: dict[str, Any],
) -> None:
    prompt = " ".join(seeded_settings["check_in_prompt"].split())

    assert (
        'a follow-up or a "something I\'ve been wondering" may open with it '
        "when it fits"
    ) in prompt
    assert "Never say what you want to learn about them." in prompt


def test_the_migration_reloads_the_check_in_prompt_where_unedited(
    engine: Engine, database_url: str, seeded_settings: dict[str, Any]
) -> None:
    downgrade_to(database_url, "0122")
    try:
        store_prompts(
            engine,
            {
                "check_in_prompt": (
                    SEED_PROMPTS_BEFORE_0123 / "check_in_prompt.txt"
                ).read_text()
            },
        )
    finally:
        migrate(database_url)
    seed_platform_settings(engine, SEED_FILE)

    assert (
        stored_setting(engine, "check_in_prompt") == seeded_settings["check_in_prompt"]
    )


def test_the_migration_keeps_a_check_in_prompt_an_admin_edited(
    engine: Engine, database_url: str
) -> None:
    downgrade_to(database_url, "0122")
    try:
        store_prompts(engine, {"check_in_prompt": "Our own Check-in prompt."})
    finally:
        migrate(database_url)
    seed_platform_settings(engine, SEED_FILE)

    assert stored_setting(engine, "check_in_prompt") == "Our own Check-in prompt."


def test_an_aim_the_last_casual_planner_dropped_is_not_carried_over(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    clock: FakeClock,
    scheduler: FakeScheduler,
    seeded_settings: dict[str, Any],
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)
    reply_to(client, chat_model, "they cut my salary by 30%", learning_aim=MONEY_AIM)
    reply_to(client, chat_model, "anyway, gotta run")
    end_current_conversation(chat_model, clock, scheduler, seeded_settings, [])
    clock.advance(timedelta(minutes=3))

    reply_to(client, chat_model, "back")

    assert CARRIED_OVER_A_BREAK not in casual_planner_saw(chat_model)
