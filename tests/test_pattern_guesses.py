from datetime import datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine

from companion.adapters.postgres.database import migrate, seed_platform_settings
from companion.core.models import (
    Curiosity,
    CuriosityAim,
    CuriositySensitivity,
    CuriosityState,
    GuessKind,
    HowSure,
)
from tests.conftest import SEED_FILE
from tests.fakes import (
    FakeAuthVerifier,
    FakeChatChannel,
    FakeClock,
    FakeScheduler,
    ScriptedChatModel,
)
from tests.telegram_helpers import connect_telegram
from tests.test_agenda import (
    EARLIER,
    ENDED,
    NOW,
    USER_ID,
    WORTH,
    asked,
    exploration,
    keep,
    observation,
    pattern,
)
from tests.test_curiosities import (
    curiosity_keeping_answer,
    end_conversation,
    new_curiosity,
    stored_curiosities,
)
from tests.test_curiosities_ask_by_migration import add_curiosity, add_user
from tests.test_curiosity_goals import store_prompts
from tests.test_curiosity_pace_in_replies import raise_first, send
from tests.test_explorations import (
    BELONG,
    aimed_of,
    explorations_of,
    suspect_belonging,
    turn_exploring_on,
)
from tests.test_pattern_tagging import turn_noticing_on
from tests.test_photo_viewing import stored_setting
from tests.test_understanding_migrations import downgrade_to

YES_TO_MEI = "What made you say yes to Mei this time?"
YES_GOAL = "whether they say yes to Mei to keep the peace"
YES_GUESS = "they go along with Mei to avoid a row, then resent it"
SEED_PROMPTS_BEFORE_0119 = Path(__file__).parent / "seed_prompts_before_0119"
RELOADED_PROMPTS = ("curiosity_keeping_prompt", "pattern_tagging_prompt")


def pattern_guess(**changes: Any) -> dict[str, Any]:
    """The yes-to-Mei Pattern guess as the keeping model writes it, with changes."""
    return {
        **new_curiosity(ask=YES_TO_MEI, why="Said yes again.", goal=YES_GOAL),
        "aim": "guess",
        "not_before": None,
        "guess": YES_GUESS,
        "guess_kind": "pattern",
        "how_sure": "low",
        "pattern_type": BELONG,
        "sign": "I2",
        **changes,
    }


def guess_of(
    pattern_type: str,
    state: CuriosityState = CuriosityState.WAITING,
    conversation_id: UUID | None = None,
) -> Curiosity:
    """A Pattern guess about a Pattern Type, waiting or raised in a Conversation."""
    raised = state != CuriosityState.WAITING
    return Curiosity(
        id=uuid4(),
        user_id=USER_ID,
        question=YES_TO_MEI,
        why="Said yes again.",
        not_before=None,
        sensitivity=CuriositySensitivity.LOW,
        state=state,
        created_at=NOW - timedelta(days=2),
        aim=CuriosityAim.GUESS,
        raised_at=NOW - timedelta(hours=1) if raised else None,
        raised_conversation_id=conversation_id if raised else None,
        guess=YES_GUESS,
        how_sure=HowSure.LOW,
        goal=YES_GOAL,
        guess_kind=GuessKind.PATTERN,
        pattern_type_id=pattern_type,
        sign_id="I2",
    )


def keeping_input(chat_model: ScriptedChatModel) -> str:
    """What the last Curiosity keeping call was given."""
    return chat_model.curiosity_keeping_calls[-1].history[0].text


def test_the_keeping_step_is_shown_the_pattern_catalog_with_ids(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    clock: FakeClock,
    scheduler: FakeScheduler,
    seeded_settings: dict[str, Any],
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)

    end_conversation(
        client, chat_model, clock, scheduler, seeded_settings, "said yes to Mei", []
    )

    shown = keeping_input(chat_model)
    assert "The Pattern Catalog" in shown
    assert f"{BELONG}: Softening disagreement to protect belonging" in shown
    assert "- I2: Reports agreeing in the moment, then resenting it later" in shown


@pytest.mark.parametrize(
    ("changes", "saved"),
    [
        ({}, ("pattern", BELONG, "I2")),
        ({"pattern_type": "MADE.UP.TYPE"}, ("open", None, None)),
        ({"sign": "I9"}, ("open", None, None)),
        ({"sign": "D1"}, ("open", None, None)),
        ({"pattern_type": None}, ("open", None, None)),
        ({"sign": None}, ("open", None, None)),
        ({"guess_kind": "open"}, ("open", None, None)),
        ({"guess_kind": "fact"}, ("fact", None, None)),
    ],
)
def test_a_pattern_guess_keeps_only_ids_in_the_catalog_else_it_is_an_open_guess(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    clock: FakeClock,
    scheduler: FakeScheduler,
    seeded_settings: dict[str, Any],
    engine: Engine,
    changes: dict[str, Any],
    saved: tuple[str, str | None, str | None],
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)

    end_conversation(
        client,
        chat_model,
        clock,
        scheduler,
        seeded_settings,
        "said yes to Mei again, stewed on it all night",
        [pattern_guess(**changes)],
    )

    [row] = stored_curiosities(engine)
    assert (row["guess_kind"], row["pattern_type_id"], row["sign_id"]) == saved
    assert (row["guess"], row["goal"]) == (YES_GUESS, YES_GOAL)


def test_a_waiting_pattern_guess_is_shown_to_the_keeping_step_with_its_ids(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    clock: FakeClock,
    scheduler: FakeScheduler,
    seeded_settings: dict[str, Any],
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)
    end_conversation(
        client,
        chat_model,
        clock,
        scheduler,
        seeded_settings,
        "said yes to Mei again",
        [pattern_guess()],
    )
    clock.advance(timedelta(days=1))

    end_conversation(
        client, chat_model, clock, scheduler, seeded_settings, "long day", []
    )

    assert f"Guess (pattern {BELONG} sign I2; how sure: low): {YES_GUESS}" in (
        keeping_input(chat_model)
    )


def test_a_waiting_pattern_guess_holds_back_a_new_question_for_that_exploration() -> (
    None
):
    belonging, worth = pattern(), pattern(pattern_type=WORTH)
    stories = [observation(), observation(pattern_type=WORTH)]
    explorations = [exploration(belonging), exploration(worth)]

    planned = keep(
        [belonging, worth],
        stories,
        explorations,
        pattern_guesses=[guess_of(BELONG)],
    )

    assert {curiosity.exploration_id for curiosity in planned.new_curiosities} == {
        explorations[1].id
    }


def test_a_new_pattern_guess_closes_the_waiting_agenda_question_for_that_pattern() -> (
    None
):
    belonging = pattern()
    its = exploration(belonging)
    waiting, attempt = asked(its, state=CuriosityState.WAITING)

    planned = keep(
        [belonging],
        [observation()],
        [its],
        [(waiting, attempt)],
        pattern_guesses=[guess_of(BELONG)],
    )

    assert planned.closed_curiosity_ids == [waiting.id]
    assert planned.new_curiosities == []


def test_a_pattern_guess_asked_in_this_conversation_holds_back_a_new_question() -> None:
    belonging = pattern()
    its = exploration(belonging)

    planned = keep(
        [belonging],
        [observation()],
        [its],
        pattern_guesses=[guess_of(BELONG, CuriosityState.RAISED, ENDED)],
    )

    assert planned.new_curiosities == []


def test_a_pattern_guess_asked_in_an_earlier_conversation_does_not_hold_it_back() -> (
    None
):
    belonging = pattern()
    its = exploration(belonging)

    planned = keep(
        [belonging],
        [observation()],
        [its],
        pattern_guesses=[guess_of(BELONG, CuriosityState.RAISED, EARLIER)],
    )

    assert [curiosity.exploration_id for curiosity in planned.new_curiosities] == [
        its.id
    ]


def test_the_agenda_writes_no_question_for_a_pattern_with_a_pattern_guess_waiting(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    clock: FakeClock,
    scheduler: FakeScheduler,
    seeded_settings: dict[str, Any],
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)
    user_id = turn_exploring_on(client, auth_verifier)
    chat_model.script_curiosity_keeping(curiosity_keeping_answer([pattern_guess()]))

    suspect_belonging(client, chat_model, clock, scheduler, seeded_settings)

    assert [item.pattern_type_id for item in explorations_of(client.engine, user_id)]
    assert aimed_of(client.engine, user_id) == []


def test_tagging_is_never_given_a_curiositys_guess_goal_or_ids(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    clock: FakeClock,
    scheduler: FakeScheduler,
    seeded_settings: dict[str, Any],
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)
    turn_noticing_on(client, auth_verifier)
    end_conversation(
        client,
        chat_model,
        clock,
        scheduler,
        seeded_settings,
        "said yes to Mei again",
        [pattern_guess()],
    )
    clock.advance(timedelta(days=1))
    send(client, chat_model, clock, "hey", **raise_first())

    end_conversation(client, chat_model, clock, scheduler, seeded_settings, "yeah", [])

    [row] = [
        row
        for row in stored_curiosities(client.engine)
        if row["question"] == YES_TO_MEI
    ]
    assert row["state"] == "raised"
    tagged = chat_model.pattern_tagging_calls[-1].history[0].text
    for hidden in (YES_GUESS, YES_GOAL, "Said yes again.", "sign I2", "Guess"):
        assert hidden not in tagged


def test_the_migration_adds_empty_pattern_guess_columns_and_keeps_rows(
    engine: Engine, database_url: str
) -> None:
    downgrade_to(database_url, "0118")
    try:
        user_id = add_user(engine)
        add_curiosity(engine, user_id, "Saved before?", datetime.now().astimezone())
    finally:
        migrate(database_url)

    [row] = [
        row for row in stored_curiosities(engine) if row["question"] == "Saved before?"
    ]
    assert (row["pattern_type_id"], row["sign_id"]) == (None, None)


def test_the_migration_reloads_the_two_prompts_where_unedited(
    engine: Engine, database_url: str, seeded_settings: dict[str, Any]
) -> None:
    downgrade_to(database_url, "0118")
    try:
        store_prompts(
            engine,
            {
                key: (SEED_PROMPTS_BEFORE_0119 / f"{key}.txt").read_text()
                for key in RELOADED_PROMPTS
            },
        )
    finally:
        migrate(database_url)
    seed_platform_settings(engine, SEED_FILE)

    for key in RELOADED_PROMPTS:
        assert stored_setting(engine, key) == seeded_settings[key]


def test_the_migration_keeps_prompts_an_admin_edited(
    engine: Engine, database_url: str
) -> None:
    downgrade_to(database_url, "0118")
    try:
        store_prompts(engine, {key: f"Our own {key}." for key in RELOADED_PROMPTS})
    finally:
        migrate(database_url)
    seed_platform_settings(engine, SEED_FILE)

    for key in RELOADED_PROMPTS:
        assert stored_setting(engine, key) == f"Our own {key}."


def test_the_prompts_ask_for_pattern_ids_and_say_a_bare_yes_is_no_evidence(
    seeded_settings: dict[str, Any],
) -> None:
    keeping = seeded_settings["curiosity_keeping_prompt"]
    tagging = seeded_settings["pattern_tagging_prompt"]

    assert '"pattern"' in keeping
    assert '"pattern_type"' in keeping and '"sign"' in keeping
    assert "leading question" in tagging
    assert 'A bare "yes"' in tagging
