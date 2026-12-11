from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import Engine, text

from companion.adapters.postgres.database import (
    MIGRATIONS_DIR,
    migrate,
    seed_platform_settings,
)
from companion.core.evals.cases import EvalCuriosity
from companion.core.evals.made_up_memory import to_curiosity
from companion.core.models import CuriosityState, GuessKind, ThreadReaction
from tests.conftest import SEED_FILE
from tests.fakes import (
    FakeAuthVerifier,
    FakeChatChannel,
    FakeClock,
    FakeScheduler,
    ScriptedChatModel,
    casual_planner_answer,
    understanding_answer,
)
from tests.telegram_helpers import connect_telegram, owner_headers
from tests.test_curiosities import (
    PRESENTATION,
    PRESENTATION_GOAL,
    end_conversation,
    end_current_conversation,
    new_curiosity,
    presentation_is_due,
    reply_instructions,
    stored_curiosities,
)
from tests.test_curiosities_ask_by_migration import add_curiosity, add_user
from tests.test_curiosity_pace import NOW
from tests.test_curiosity_pace_in_replies import raise_first, send
from tests.test_needs_treat_curiosities import set_treatment
from tests.test_older_summaries import set_settings
from tests.test_photo_viewing import stored_setting
from tests.test_understanding_migrations import downgrade_to, key_after_rename

FOLLOWING_UP = (
    "A Curiosity Zeph asked earlier in this Conversation, which it is following up"
)
FOLLOW_UP_FOR_REPLY = "Follow up on what you asked them earlier in this Conversation."
NEVER_THE_GUESS = "a thought of your own (never your guess about them)"
BUILD = "What made you take on the van build yourself?"
BUILD_GOAL = "whether they took on the build because they enjoy the challenge"
BUILD_GUESS = "they enjoy the challenge more than the result"
SEED_PROMPTS_BEFORE_0118 = Path(__file__).parent / "seed_prompts_before_0118"
RELOADED_PROMPTS = ("reply_plan_prompt", "curiosity_keeping_prompt")


def seed_prompt_before_0118(key: str) -> str:
    """A seed prompt as it was before migration 0118 changed it."""
    return (SEED_PROMPTS_BEFORE_0118 / f"{key}.txt").read_text()


def store_prompts(engine: Engine, prompts: dict[str, str]) -> None:
    """Store prompts in Platform Settings, by key."""
    with engine.begin() as connection:
        for key, value in prompts.items():
            connection.execute(
                text(
                    "UPDATE platform_settings "
                    "SET value = to_jsonb(CAST(:value AS TEXT)) WHERE key = :key"
                ),
                {"key": key, "value": value},
            )


def row_for(engine: Engine, question: str = PRESENTATION) -> dict[str, Any]:
    """Read the saved Curiosity with this question."""
    [row] = [row for row in stored_curiosities(engine) if row["question"] == question]
    return row


def presentation_is_asked(
    client: TestClient,
    chat_model: ScriptedChatModel,
    clock: FakeClock,
    scheduler: FakeScheduler,
    seeded_settings: dict[str, Any],
) -> None:
    """Save the presentation Curiosity, then ask it in a reply on the day it is due."""
    presentation_is_due(client, chat_model, clock, scheduler, seeded_settings)
    send(client, chat_model, clock, "hey you", **raise_first())


def judge_presentation(
    chat_model: ScriptedChatModel,
    clock: FakeClock,
    scheduler: FakeScheduler,
    seeded_settings: dict[str, Any],
    **judged: Any,
) -> None:
    """End the Conversation with the keeping step judging the presentation."""
    end_current_conversation(
        chat_model, clock, scheduler, seeded_settings, [{"curiosity": 1, **judged}]
    )


def saved_today(engine: Engine) -> date:
    """The day the presentation Curiosity was raised, as stored."""
    raised_at: datetime = row_for(engine)["raised_at"]
    return raised_at.date()


def test_a_new_curiosity_is_saved_with_its_goal_and_kind_of_guess(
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
    guess = {"aim": "guess", "guess": BUILD_GUESS, "how_sure": "low"}
    end_conversation(
        client,
        chat_model,
        clock,
        scheduler,
        seeded_settings,
        "spent all weekend on the van again",
        [
            new_curiosity(),
            {
                **new_curiosity(ask=BUILD, goal=BUILD_GOAL),
                **guess,
                "guess_kind": "open",
            },
            {**new_curiosity(ask="Fact?"), **guess, "guess_kind": "fact"},
            {**new_curiosity(ask="Pattern?"), **guess, "guess_kind": "pattern"},
            {**new_curiosity(ask="No kind?"), **guess},
            new_curiosity(ask="No goal?", goal=None),
        ],
    )

    saved = {
        row["question"]: (row["goal"], row["guess_kind"])
        for row in stored_curiosities(engine)
    }
    assert saved == {
        PRESENTATION: (PRESENTATION_GOAL, "none"),
        BUILD: (BUILD_GOAL, "open"),
        "Fact?": (PRESENTATION_GOAL, "fact"),
        "Pattern?": (PRESENTATION_GOAL, "open"),
        "No kind?": (PRESENTATION_GOAL, "fact"),
    }


@pytest.mark.parametrize(
    ("judged", "state", "days_to_wait"),
    [
        ({"reaction": "engaged", "outcome": "learned"}, "closed", None),
        ({"reaction": "engaged", "outcome": "partly"}, "waiting", 3),
        ({"reaction": "engaged", "outcome": "not_learned"}, "waiting", 3),
        ({"outcome": "partly"}, "waiting", 3),
        ({"reaction": "changed_subject", "outcome": "partly"}, "waiting", 0),
        ({"reaction": "brushed_off", "outcome": "partly"}, "raised", None),
        ({"reaction": "asked_to_drop", "outcome": "learned"}, "raised", None),
        ({"reaction": "engaged"}, "raised", None),
    ],
)
def test_the_outcome_decides_whether_a_raised_curiosity_closes_or_comes_back(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    clock: FakeClock,
    scheduler: FakeScheduler,
    seeded_settings: dict[str, Any],
    engine: Engine,
    judged: dict[str, Any],
    state: str,
    days_to_wait: int | None,
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)
    presentation_is_asked(client, chat_model, clock, scheduler, seeded_settings)
    send(client, chat_model, clock, "it went ok I guess")

    judge_presentation(chat_model, clock, scheduler, seeded_settings, **judged)
    row = row_for(engine)
    today = saved_today(engine)

    assert row["state"] == state
    assert row["outcome"] == judged.get("outcome")
    assert row["raised_at"] is not None
    if days_to_wait is not None:
        not_before = None if days_to_wait == 0 else today + timedelta(days=days_to_wait)
        assert row["not_before"] == not_before
        assert row["not_after"] == (not_before or today) + timedelta(days=7)


def test_the_guess_result_is_kept_only_for_a_curiosity_with_a_guess(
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
    set_settings(
        client,
        auth_verifier,
        {"curiosities_per_conversation": 2, "curiosities_per_reply": 2},
    )
    end_conversation(
        client,
        chat_model,
        clock,
        scheduler,
        seeded_settings,
        "spent all weekend on the van again",
        [
            new_curiosity(not_before=None),
            {
                **new_curiosity(ask=BUILD, goal=BUILD_GOAL, not_before=None),
                "aim": "guess",
                "guess": BUILD_GUESS,
                "guess_kind": "open",
            },
        ],
    )
    send(
        client,
        chat_model,
        clock,
        "hey",
        bring_up=[{"curiosity": 1, "how": "lead"}, {"curiosity": 2, "how": "weave"}],
    )

    end_current_conversation(
        chat_model,
        clock,
        scheduler,
        seeded_settings,
        [
            {"curiosity": 1, "outcome": "learned", "guess_result": "confirmed"},
            {"curiosity": 2, "outcome": "learned", "guess_result": "wrong"},
        ],
    )
    results = {
        row["question"]: (row["state"], row["outcome"], row["guess_result"])
        for row in stored_curiosities(engine)
    }

    assert results == {
        PRESENTATION: ("closed", "learned", None),
        BUILD: ("closed", "learned", "wrong"),
    }


def test_a_partly_learned_curiosity_is_offered_again_only_after_the_wait(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    clock: FakeClock,
    scheduler: FakeScheduler,
    seeded_settings: dict[str, Any],
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)
    set_settings(client, auth_verifier, {"curiosity_replies_between": 1})
    presentation_is_asked(client, chat_model, clock, scheduler, seeded_settings)
    send(client, chat_model, clock, "it was fine")
    judge_presentation(chat_model, clock, scheduler, seeded_settings, outcome="partly")

    clock.advance(timedelta(days=2))
    too_soon = send(client, chat_model, clock, "morning")
    clock.advance(timedelta(days=1, hours=1))
    after_the_wait = send(client, chat_model, clock, "morning again")

    assert f"] {PRESENTATION}" not in too_soon
    assert f"[1] {PRESENTATION}" in after_the_wait


def test_a_curiosity_left_after_a_subject_change_is_offered_at_the_next_chance(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    clock: FakeClock,
    scheduler: FakeScheduler,
    seeded_settings: dict[str, Any],
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)
    set_settings(client, auth_verifier, {"curiosity_replies_between": 1})
    presentation_is_asked(client, chat_model, clock, scheduler, seeded_settings)
    send(
        client,
        chat_model,
        clock,
        "oh did I tell you I got a cat",
        curiosity_taken="changed_subject",
    )
    end_current_conversation(
        chat_model,
        clock,
        scheduler,
        seeded_settings,
        [{"curiosity": 1, "outcome": "not_learned"}],
    )

    next_time = send(client, chat_model, clock, "hey again")

    assert f"[1] {PRESENTATION}" in next_time


def test_the_casual_planner_follows_up_the_curiosity_asked_with_its_goal(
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
    presentation_is_asked(client, chat_model, clock, scheduler, seeded_settings)
    raised_at = row_for(engine)["raised_at"]

    clock.advance(timedelta(minutes=1))
    chat_model.script_casual_planner(
        casual_planner_answer(curiosity_taken="engaged", follow_up_curiosity=True)
    )
    seen_by_reply = reply_instructions(client, chat_model, "fine")
    seen_by_plan = chat_model.casual_planner_calls[-1].history[0].text
    with engine.connect() as connection:
        form = connection.execute(
            text("SELECT form FROM casual_plans ORDER BY made_at DESC LIMIT 1")
        ).scalar_one()

    assert (
        f"{FOLLOWING_UP}: {PRESENTATION} What Zeph wants to learn: "
        f"{PRESENTATION_GOAL}. How they've taken it so far: not known yet."
    ) in seen_by_plan
    assert FOLLOW_UP_FOR_REPLY in seen_by_reply
    assert f"- What you asked: {PRESENTATION}" in seen_by_reply
    assert form["follow_up_curiosity"] is True
    assert row_for(engine)["reaction"] == "engaged"
    assert row_for(engine)["raised_at"] == raised_at


def test_a_subject_change_keeps_the_follow_up_and_a_brush_off_ends_it(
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
    presentation_is_asked(client, chat_model, clock, scheduler, seeded_settings)

    send(client, chat_model, clock, "got a cat!", curiosity_taken="changed_subject")
    after_subject_change = send(client, chat_model, clock, "she's tiny")
    send(client, chat_model, clock, "dunno", curiosity_taken="brushed_off")
    after_brush_off = send(client, chat_model, clock, "anyway")

    assert "How they've taken it so far: they changed the subject." in (
        after_subject_change
    )
    assert FOLLOWING_UP not in after_brush_off
    assert row_for(engine)["reaction"] == "brushed_off"


def test_the_follow_up_never_uses_the_guess_as_its_own_thought(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    clock: FakeClock,
    scheduler: FakeScheduler,
    seeded_settings: dict[str, Any],
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)
    presentation_is_asked(client, chat_model, clock, scheduler, seeded_settings)

    clock.advance(timedelta(minutes=1))
    chat_model.script_casual_planner(
        casual_planner_answer(curiosity_taken="engaged", follow_up_curiosity=True)
    )
    seen_by_reply = reply_instructions(client, chat_model, "dunno")
    seen_by_plan = chat_model.casual_planner_calls[-1].history[0].text

    assert NEVER_THE_GUESS in seen_by_plan
    assert NEVER_THE_GUESS in seen_by_reply


def test_no_follow_up_under_a_need_that_never_asks_or_while_overwhelmed(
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
    presentation_is_asked(client, chat_model, clock, scheduler, seeded_settings)
    set_treatment(client, owner_headers(client, auth_verifier), "Ask more", "never")
    clock.advance(timedelta(minutes=1))
    chat_model.script_casual_planner(
        casual_planner_answer(need="Ask more", follow_up_curiosity=True)
    )
    under_never = reply_instructions(client, chat_model, "fine")
    clock.advance(timedelta(minutes=1))
    chat_model.script_understanding(understanding_answer(distress="overwhelmed"))
    chat_model.script_casual_planner(
        casual_planner_answer(curiosity_taken="brushed_off", follow_up_curiosity=True)
    )
    overwhelmed = reply_instructions(client, chat_model, "actually everything is awful")
    plan_while_overwhelmed = chat_model.casual_planner_calls[-1].history[0].text

    assert FOLLOW_UP_FOR_REPLY not in under_never
    assert FOLLOW_UP_FOR_REPLY not in overwhelmed
    assert "Don't follow it up in this reply" in plan_while_overwhelmed
    assert row_for(engine)["reaction"] == "brushed_off"


def test_a_casual_planner_with_nothing_asked_earlier_cannot_follow_up(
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
    chat_model.script_casual_planner(
        casual_planner_answer(curiosity_taken="engaged", follow_up_curiosity=True)
    )
    instructions = reply_instructions(client, chat_model, "hey")

    assert FOLLOW_UP_FOR_REPLY not in instructions


def test_an_eval_curiosity_asked_in_this_conversation_is_saved_raised() -> None:
    open_conversation = uuid4()
    curiosity = EvalCuriosity(
        question=BUILD,
        why="Every weekend on the van.",
        goal=BUILD_GOAL,
        guess=BUILD_GUESS,
        guess_kind=GuessKind.OPEN,
        raised_in_this_conversation=True,
        reaction=ThreadReaction.CHANGED_SUBJECT,
    )

    raised = to_curiosity(uuid4(), curiosity, NOW, open_conversation)
    waiting = to_curiosity(uuid4(), curiosity, NOW, None)

    assert raised.state == CuriosityState.RAISED
    assert raised.raised_conversation_id == open_conversation
    assert raised.reaction == ThreadReaction.CHANGED_SUBJECT
    assert (raised.goal, raised.guess_kind) == (BUILD_GOAL, GuessKind.OPEN)
    assert waiting.state == CuriosityState.WAITING
    assert waiting.reaction is None


def test_the_migration_adds_empty_goal_and_outcome_columns_and_keeps_rows(
    engine: Engine, database_url: str
) -> None:
    config = Config()
    config.set_main_option("script_location", str(MIGRATIONS_DIR))
    config.set_main_option("sqlalchemy.url", database_url.replace("%", "%%"))
    command.downgrade(config, "0117")
    try:
        user_id = add_user(engine)
        add_curiosity(engine, user_id, "Saved before?", datetime.now().astimezone())
    finally:
        migrate(database_url)

    [row] = [
        row for row in stored_curiosities(engine) if row["question"] == "Saved before?"
    ]
    assert (row["goal"], row["guess_kind"], row["outcome"], row["guess_result"]) == (
        None,
        None,
        None,
        None,
    )


def test_the_migration_reloads_the_two_prompts_where_unedited(
    engine: Engine, database_url: str, seeded_settings: dict[str, Any]
) -> None:
    downgrade_to(database_url, "0117")
    try:
        store_prompts(
            engine, {key: seed_prompt_before_0118(key) for key in RELOADED_PROMPTS}
        )
    finally:
        migrate(database_url)
    seed_platform_settings(engine, SEED_FILE)

    for key in RELOADED_PROMPTS:
        assert (
            stored_setting(engine, key_after_rename(key))
            == seeded_settings[key_after_rename(key)]
        )


def test_the_migration_keeps_prompts_an_admin_edited(
    engine: Engine, database_url: str
) -> None:
    downgrade_to(database_url, "0117")
    try:
        store_prompts(engine, {key: f"Our own {key}." for key in RELOADED_PROMPTS})
    finally:
        migrate(database_url)
    seed_platform_settings(engine, SEED_FILE)

    for key in RELOADED_PROMPTS:
        assert stored_setting(engine, key_after_rename(key)) == f"Our own {key}."


def test_the_prompts_say_how_to_follow_up_and_what_each_reaction_means(
    seeded_settings: dict[str, Any],
) -> None:
    casual_plan = seeded_settings["casual_planner_prompt"]
    keeping = seeded_settings["curiosity_keeping_prompt"]

    assert "it may just be how they text" in casual_plan
    assert "Never say Zeph's guess out loud" in casual_plan
    assert "circle back when there's an opening" in casual_plan
    assert "follow_up_curiosity" in casual_plan
    assert '"changed_subject"' in casual_plan
    assert '"goal"' in keeping
    assert '"guess_kind"' in keeping
    assert '"outcome"' in keeping
    assert '"guess_result"' in keeping
    assert "it may just be how they text" in keeping


def test_a_curiosity_back_after_partly_is_asked_from_a_different_angle(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    clock: FakeClock,
    scheduler: FakeScheduler,
    seeded_settings: dict[str, Any],
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)
    set_settings(client, auth_verifier, {"curiosity_replies_between": 1})
    presentation_is_asked(client, chat_model, clock, scheduler, seeded_settings)
    send(client, chat_model, clock, "it was fine")
    judge_presentation(chat_model, clock, scheduler, seeded_settings, outcome="partly")
    clock.advance(timedelta(days=4))

    seen_by_plan = send(client, chat_model, clock, "morning", **raise_first())
    seen_by_reply = chat_model.calls[-1].instructions

    angle = (
        "Asked before and only partly learned: come at what Zeph wants to "
        "learn from a different angle; don't repeat the question."
    )
    assert f"[1] {PRESENTATION}" in seen_by_plan
    assert angle in seen_by_plan
    assert angle in seen_by_reply


def test_a_curiosity_closed_after_a_subject_change_is_listed_as_asked_recently(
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
    presentation_is_asked(client, chat_model, clock, scheduler, seeded_settings)
    send(client, chat_model, clock, "got a cat!", curiosity_taken="changed_subject")
    judge_presentation(
        chat_model,
        clock,
        scheduler,
        seeded_settings,
        outcome="partly",
    )
    with engine.begin() as connection:
        connection.execute(text("UPDATE curiosities SET state = 'closed'"))

    end_conversation(
        client, chat_model, clock, scheduler, seeded_settings, "hi again", []
    )
    keeper_saw = chat_model.curiosity_keeping_calls[-1].history[0].text

    assert f"- {PRESENTATION} (they changed the subject)" in keeper_saw
