from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine

from companion.adapters.postgres.database import migrate, seed_platform_settings
from tests.conftest import SEED_FILE
from tests.fakes import (
    FakeAuthVerifier,
    FakeChatChannel,
    FakeClock,
    FakeScheduler,
    ScriptedChatModel,
)
from tests.telegram_helpers import connect_telegram, owner_headers
from tests.test_curiosities import (
    PRESENTATION,
    PRESENTATION_GOAL,
    end_current_conversation,
    presentation_is_due,
    stored_curiosities,
)
from tests.test_curiosity_goals import row_for, store_prompts
from tests.test_curiosity_pace_in_replies import NONE_OFFERED, raise_first, send
from tests.test_learning_aim import MONEY_AIM, saved_learning_aims
from tests.test_life_threads import start_mei_thread
from tests.test_needs_treat_curiosities import set_treatment
from tests.test_photo_viewing import stored_setting
from tests.test_understanding_migrations import downgrade_to

SEED_PROMPTS_BEFORE_0124 = Path(__file__).parent / "seed_prompts_before_0124"
PRESENTATION_AIM = {
    **MONEY_AIM,
    "aim": "how the board presentation went",
    "from": "curiosity",
    "curiosity": 1,
    "learned_so_far": ["it went well"],
    "still_missing": ["what the board said about the budget"],
}
MEI_AIM = {
    **MONEY_AIM,
    "aim": "how things are with Mei now",
    "from": "thread",
    "thread": 1,
    "learned_so_far": ["they spoke on the phone"],
    "still_missing": ["whether they made up", "who will look after mum"],
}
COOKING_AIM = {
    **MONEY_AIM,
    "aim": "keep the chat going about dinner",
    "from": "engaging",
    "learned_so_far": [],
    "still_missing": [],
}
MONEY_GOAL = "any debts or fixed costs; whether they'd take any job"


def keeper_saw(chat_model: ScriptedChatModel) -> str:
    """What the last Curiosity keeping call was given."""
    return chat_model.curiosity_keeping_calls[-1].history[0].text


def curiosities_from_aims(engine: Engine) -> list[dict[str, Any]]:
    """The saved Curiosities written from a Learning Aim, oldest first."""
    return [row for row in stored_curiosities(engine) if row["aim"] == "learning_aim"]


def end_now(
    chat_model: ScriptedChatModel,
    clock: FakeClock,
    scheduler: FakeScheduler,
    seeded_settings: dict[str, Any],
    curiosities: list[dict[str, Any]] | None = None,
) -> None:
    """End the Conversation, with the keeping model writing the given entries."""
    end_current_conversation(
        chat_model, clock, scheduler, seeded_settings, curiosities or []
    )


def test_a_curiosity_marked_learned_is_not_offered_again_and_closes_at_the_end(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    clock: FakeClock,
    scheduler: FakeScheduler,
    seeded_settings: dict[str, Any],
    engine: Engine,
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)
    presentation_is_due(client, chat_model, clock, scheduler, seeded_settings)
    learned = {**PRESENTATION_AIM, "status": "learned", "still_missing": []}

    first = send(
        client, chat_model, clock, "the board loved it btw", learning_aim=learned
    )
    second = send(client, chat_model, clock, "anyway, long day")
    end_now(chat_model, clock, scheduler, seeded_settings)

    assert PRESENTATION in first
    assert NONE_OFFERED in second
    assert row_for(engine)["state"] == "closed"


def test_a_learned_curiosity_is_still_offered_in_a_later_conversation_if_it_stayed_open(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    clock: FakeClock,
    scheduler: FakeScheduler,
    seeded_settings: dict[str, Any],
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)
    presentation_is_due(client, chat_model, clock, scheduler, seeded_settings)

    send(client, chat_model, clock, "hey", learning_aim=PRESENTATION_AIM)
    end_now(chat_model, clock, scheduler, seeded_settings)
    later = send(client, chat_model, clock, "morning")

    assert PRESENTATION in later


def test_a_curiosity_asked_and_then_marked_learned_is_not_followed_up(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    clock: FakeClock,
    scheduler: FakeScheduler,
    seeded_settings: dict[str, Any],
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)
    presentation_is_due(client, chat_model, clock, scheduler, seeded_settings)
    learned_later = {
        **PRESENTATION_AIM,
        "curiosity": None,
        "status": "learned",
        "still_missing": [],
    }

    send(
        client,
        chat_model,
        clock,
        "hey you",
        learning_aim=PRESENTATION_AIM,
        **raise_first(),
    )
    send(client, chat_model, clock, "it went great", learning_aim=learned_later)
    after = send(client, chat_model, clock, "anyway")

    assert "which it is following up" not in after


def test_an_unlearned_conversation_aim_becomes_one_curiosity_with_what_is_missing(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    clock: FakeClock,
    scheduler: FakeScheduler,
    seeded_settings: dict[str, Any],
    engine: Engine,
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)
    send(client, chat_model, clock, "they cut my salary by 30%", learning_aim=MONEY_AIM)
    send(client, chat_model, clock, "maybe 3 months savings", learning_aim=MONEY_AIM)

    end_now(
        chat_model,
        clock,
        scheduler,
        seeded_settings,
        [
            {
                "learning_aim": 1,
                "ask": "How are you feeling about money since the pay cut?",
                "why": "Their salary was cut by 30%.",
            }
        ],
    )

    [kept] = curiosities_from_aims(engine)
    assert kept["question"] == "How are you feeling about money since the pay cut?"
    assert kept["why"] == "Their salary was cut by 30%."
    assert kept["goal"] == MONEY_GOAL
    assert kept["state"] == "waiting"
    assert kept["not_before"] is None
    assert kept["not_after"] is not None
    assert kept["source_life_thread_id"] is None
    seen = keeper_saw(chat_model)
    assert (
        "[1] (from the conversation; learning) understand their money situation: "
        "savings, how long they can last. Learned so far: about 3 months of "
        "savings; mum may help. Still missing: any debts or fixed costs; "
        "whether they'd take any job."
    ) in seen


def test_without_the_models_words_the_aim_itself_is_asked(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    clock: FakeClock,
    scheduler: FakeScheduler,
    seeded_settings: dict[str, Any],
    engine: Engine,
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)
    send(client, chat_model, clock, "they cut my salary", learning_aim=MONEY_AIM)

    end_now(chat_model, clock, scheduler, seeded_settings)

    [kept] = curiosities_from_aims(engine)
    assert kept["question"] == MONEY_AIM["aim"]
    assert kept["goal"] == MONEY_GOAL
    assert "about 3 months of savings" in kept["why"]


def test_an_unlearned_thread_aim_becomes_a_curiosity_linked_to_its_thread(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    clock: FakeClock,
    scheduler: FakeScheduler,
    seeded_settings: dict[str, Any],
    engine: Engine,
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)
    start_mei_thread(client, chat_model, clock, scheduler, seeded_settings)

    send(client, chat_model, clock, "Mei called me today", learning_aim=MEI_AIM)
    send(
        client,
        chat_model,
        clock,
        "Mei again",
        learning_aim={**MEI_AIM, "thread": None},
    )
    end_now(chat_model, clock, scheduler, seeded_settings)

    [kept] = curiosities_from_aims(engine)
    assert kept["goal"] == "whether they made up; who will look after mum"
    assert kept["source_life_thread_id"] is not None


def test_a_learned_or_engaging_aim_writes_no_curiosity(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    clock: FakeClock,
    scheduler: FakeScheduler,
    seeded_settings: dict[str, Any],
    engine: Engine,
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)
    learned = {**MONEY_AIM, "status": "learned", "still_missing": []}

    send(client, chat_model, clock, "they cut my salary", learning_aim=MONEY_AIM)
    send(client, chat_model, clock, "mum will cover rent", learning_aim=learned)
    send(
        client,
        chat_model,
        clock,
        "what should i cook",
        learning_aim={**COOKING_AIM, "changed_because": "said all they had to say"},
    )
    end_now(chat_model, clock, scheduler, seeded_settings)

    assert curiosities_from_aims(engine) == []


@pytest.mark.parametrize(
    "brush_off",
    [
        [{**MONEY_AIM, "status": "set_aside", "changed_because": "brushed_off"}],
        [{**COOKING_AIM, "changed_because": "brushed_off"}],
    ],
    ids=["aim set aside", "next aim says why"],
)
def test_a_brushed_off_aim_writes_no_curiosity(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    clock: FakeClock,
    scheduler: FakeScheduler,
    seeded_settings: dict[str, Any],
    engine: Engine,
    brush_off: list[dict[str, Any]],
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)
    send(client, chat_model, clock, "they cut my salary", learning_aim=MONEY_AIM)

    for aim in brush_off:
        send(client, chat_model, clock, "can we not talk money", learning_aim=aim)
    end_now(chat_model, clock, scheduler, seeded_settings)

    assert curiosities_from_aims(engine) == []
    assert "brushed off" in keeper_saw(chat_model)


def test_an_aim_set_aside_for_another_reason_is_still_kept(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    clock: FakeClock,
    scheduler: FakeScheduler,
    seeded_settings: dict[str, Any],
    engine: Engine,
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)
    send(client, chat_model, clock, "they cut my salary", learning_aim=MONEY_AIM)
    send(
        client,
        chat_model,
        clock,
        "oh my sister just got engaged!",
        learning_aim={
            **COOKING_AIM,
            "aim": "how they feel about the engagement",
            "from": "conversation",
            "status": "learned",
            "changed_because": "something richer came up",
        },
    )
    end_now(chat_model, clock, scheduler, seeded_settings)

    [kept] = curiosities_from_aims(engine)
    assert kept["goal"] == MONEY_GOAL


def test_a_curiosity_aim_not_fully_learned_has_its_goal_narrowed(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    clock: FakeClock,
    scheduler: FakeScheduler,
    seeded_settings: dict[str, Any],
    engine: Engine,
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)
    presentation_is_due(client, chat_model, clock, scheduler, seeded_settings)

    send(client, chat_model, clock, "it went well", learning_aim=PRESENTATION_AIM)
    end_now(chat_model, clock, scheduler, seeded_settings)

    presentation = row_for(engine)
    assert presentation["state"] == "waiting"
    assert presentation["goal"] == "what the board said about the budget"
    assert "Curiosity [1]" in keeper_saw(chat_model)
    assert curiosities_from_aims(engine) == []


def test_an_asked_curiosity_judged_partly_has_its_goal_narrowed(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    clock: FakeClock,
    scheduler: FakeScheduler,
    seeded_settings: dict[str, Any],
    engine: Engine,
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)
    presentation_is_due(client, chat_model, clock, scheduler, seeded_settings)

    send(
        client,
        chat_model,
        clock,
        "hey you",
        learning_aim=PRESENTATION_AIM,
        **raise_first(),
    )
    send(
        client,
        chat_model,
        clock,
        "it went well",
        learning_aim={**PRESENTATION_AIM, "curiosity": None},
    )
    end_now(
        chat_model,
        clock,
        scheduler,
        seeded_settings,
        [{"curiosity": 1, "reaction": "engaged", "outcome": "partly"}],
    )

    presentation = row_for(engine)
    assert presentation["outcome"] == "partly"
    assert presentation["goal"] == "what the board said about the budget"


def test_a_brushed_off_curiosity_keeps_its_goal(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    clock: FakeClock,
    scheduler: FakeScheduler,
    seeded_settings: dict[str, Any],
    engine: Engine,
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)
    presentation_is_due(client, chat_model, clock, scheduler, seeded_settings)

    send(
        client,
        chat_model,
        clock,
        "hey you",
        learning_aim=PRESENTATION_AIM,
        **raise_first(),
    )
    end_now(
        chat_model,
        clock,
        scheduler,
        seeded_settings,
        [{"curiosity": 1, "reaction": "brushed_off", "outcome": "not_learned"}],
    )

    assert row_for(engine)["goal"] == PRESENTATION_GOAL


def test_the_seeded_keeping_prompt_reads_the_learning_aims(
    seeded_settings: dict[str, Any],
) -> None:
    prompt = seeded_settings["curiosity_keeping_prompt"]

    assert "learning aims Zeph held in this Conversation" in prompt
    assert '{"learning_aim": <number>, "ask": "...", "why": "..."' in prompt
    assert "Code writes the Curiosity" in prompt
    assert "never write another Curiosity for it" in prompt
    assert "what is still missing" in prompt


def test_the_migration_reloads_the_keeping_prompt_where_unedited(
    engine: Engine, database_url: str, seeded_settings: dict[str, Any]
) -> None:
    downgrade_to(database_url, "0123")
    try:
        store_prompts(
            engine,
            {
                "curiosity_keeping_prompt": (
                    SEED_PROMPTS_BEFORE_0124 / "curiosity_keeping_prompt.txt"
                ).read_text()
            },
        )
    finally:
        migrate(database_url)
    seed_platform_settings(engine, SEED_FILE)

    assert (
        stored_setting(engine, "curiosity_keeping_prompt")
        == seeded_settings["curiosity_keeping_prompt"]
    )


def test_the_migration_keeps_a_keeping_prompt_an_admin_edited(
    engine: Engine, database_url: str
) -> None:
    downgrade_to(database_url, "0123")
    try:
        store_prompts(engine, {"curiosity_keeping_prompt": "Our own keeping prompt."})
    finally:
        migrate(database_url)
    seed_platform_settings(engine, SEED_FILE)

    assert (
        stored_setting(engine, "curiosity_keeping_prompt") == "Our own keeping prompt."
    )


def test_under_a_need_that_never_asks_the_aim_points_at_no_curiosity(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    clock: FakeClock,
    scheduler: FakeScheduler,
    seeded_settings: dict[str, Any],
    engine: Engine,
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)
    presentation_is_due(client, chat_model, clock, scheduler, seeded_settings)
    set_treatment(client, owner_headers(client, auth_verifier), "Ask more", "never")

    send(
        client,
        chat_model,
        clock,
        "it went well",
        need="Ask more",
        learning_aim=PRESENTATION_AIM,
    )
    end_now(chat_model, clock, scheduler, seeded_settings)

    [saved] = [aim for aim in saved_learning_aims(engine) if aim is not None]
    assert saved["curiosity_id"] is None
    assert row_for(engine)["goal"] == PRESENTATION_GOAL
