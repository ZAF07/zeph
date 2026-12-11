import json
import logging
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

import pytest
from sqlalchemy import Engine, text

from companion.adapters.postgres.database import migrate, seed_platform_settings
from tests.conftest import SEED_FILE
from tests.test_curiosities_ask_by_migration import add_user
from tests.test_photo_viewing import stored_setting
from tests.test_understanding_migrations import downgrade_to

OLD_SEED_PROMPTS = Path(__file__).parent / "seed_prompts_before_0131"
NOW = datetime(2026, 12, 4, 9, 0, tzinfo=UTC)
ADMIN_PORTRAIT_PROMPT = "Our own Portrait prompt."
ADMIN_TAGGING_PROMPT = "Our own tagging prompt, worth keeping."


def old_seed_prompt(key: str) -> str:
    """Read a prompt as it was seeded before migration 0131."""
    return (OLD_SEED_PROMPTS / f"{key}.txt").read_text()


def store_settings(engine: Engine, settings: dict[str, Any]) -> None:
    """Store Platform Settings by key, adding any the current seed has no more."""
    with engine.begin() as connection:
        for key, value in settings.items():
            connection.execute(
                text(
                    "INSERT INTO platform_settings (key, value, updated_at) "
                    "VALUES (:key, CAST(:value AS jsonb), now()) "
                    "ON CONFLICT (key) DO UPDATE SET value = excluded.value"
                ),
                {"key": key, "value": json.dumps(value)},
            )


def add_curiosity(
    engine: Engine, user_id: UUID, question: str, aim: str, guess_kind: str | None
) -> None:
    """Add a waiting Curiosity in SQL, as the database is at revision 0130."""
    with engine.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO curiosities (id, user_id, question, why, sensitivity, "
                "state, created_at, aim, guess, guess_kind) VALUES (:id, :user_id, "
                ":question, '', 'low', 'waiting', :now, :aim, :guess, :guess_kind)"
            ),
            {
                "id": uuid4(),
                "user_id": user_id,
                "question": question,
                "now": NOW,
                "aim": aim,
                "guess": "they hold back" if guess_kind else None,
                "guess_kind": guess_kind,
            },
        )


def add_eval_case(engine: Engine, key: str, eval_name: str, edited: bool) -> None:
    """Add an Eval Case, as the seed or an Admin left it."""
    with engine.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO eval_cases (key, eval, content, edited, created_at, "
                "updated_at) VALUES (:key, :eval, '{}', :edited, :now, :now)"
            ),
            {"key": key, "eval": eval_name, "edited": edited, "now": NOW},
        )


def add_eval_run(engine: Engine) -> UUID:
    """Add a run of the Tagging and Understanding Evals, with a case of each."""
    run_id = uuid4()
    snapshot = [
        {"key": "a-tagging-case", "eval": "tagging", "content": {}, "archived": False},
        {"key": "an-understanding-case", "eval": "understanding", "content": {}},
    ]
    with engine.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO eval_runs (id, started_from, state, evals, queued_at, "
                "cases_snapshot) VALUES (:id, 'dashboard', 'finished', "
                '\'["tagging", "understanding"]\', :now, CAST(:snapshot AS jsonb))'
            ),
            {"id": run_id, "now": NOW, "snapshot": json.dumps(snapshot)},
        )
    return run_id


def set_up_at_0130(engine: Engine, database_url: str) -> UUID:
    """Move back to revision 0130 and leave old-pipeline data behind, then migrate.

    Returns:
        The ID of the User who had old Curiosities.
    """
    downgrade_to(database_url, "0130")
    try:
        user_id = add_user(engine)
        add_curiosity(engine, user_id, "Agenda question?", "exploration", None)
        add_curiosity(engine, user_id, "Opening question?", "opening", None)
        add_curiosity(engine, user_id, "Starter question?", "starter", None)
        add_curiosity(engine, user_id, "Prediction question?", "prediction", None)
        add_curiosity(engine, user_id, "A pattern guess?", "guess", "pattern")
        add_curiosity(engine, user_id, "How did it go?", "look_back", None)
        store_settings(
            engine,
            {
                "reply_plan_prompt": old_seed_prompt("reply_plan_prompt"),
                "curiosity_keeping_prompt": old_seed_prompt("curiosity_keeping_prompt"),
                "portrait_prompt": ADMIN_PORTRAIT_PROMPT,
                "pattern_tagging_prompt": ADMIN_TAGGING_PROMPT,
                "pattern_keeping_prompt": "A seed nobody edited.",
                "agenda_size": 3,
                "familiarity_conversations": 5,
                "exploration_wait_days": 4,
            },
        )
        with engine.begin() as connection:
            connection.execute(
                text(
                    "UPDATE users SET settings_changed_in_chat = jsonb_build_object("
                    "'contested_gathering', '2026-11-30T10:00:00+00:00', "
                    "'directness', '2026-11-30T10:00:00+00:00') WHERE id = :id"
                ),
                {"id": user_id},
            )
            connection.execute(
                text(
                    "INSERT INTO feature_switches (feature, is_on) "
                    "VALUES ('pattern_noticing', true)"
                )
            )
        add_eval_case(engine, "a-tagging-case", "tagging", edited=True)
        add_eval_case(engine, "agenda-unclear-story-asked", "understanding", False)
        add_eval_case(engine, "agenda-counter-test-asked", "understanding", True)
        add_eval_run(engine)
    finally:
        migrate(database_url)
    seed_platform_settings(engine, SEED_FILE)
    return user_id


def rows(engine: Engine, sql: str) -> list[Any]:
    """Read every row of a query."""
    with engine.connect() as connection:
        return list(connection.execute(text(sql)))


def test_the_old_pipelines_curiosities_go_and_a_pattern_guess_becomes_open(
    engine: Engine, database_url: str
) -> None:
    set_up_at_0130(engine, database_url)

    assert rows(
        engine, "SELECT question, aim, guess_kind FROM curiosities ORDER BY position"
    ) == [("A pattern guess?", "guess", "open"), ("How did it go?", "look_back", None)]


def test_old_settings_go_the_wait_is_renamed_and_prompts_reload_unless_edited(
    engine: Engine,
    database_url: str,
    seeded_settings: dict[str, Any],
    caplog: pytest.LogCaptureFixture,
) -> None:
    with caplog.at_level(logging.WARNING):
        set_up_at_0130(engine, database_url)

    keys = {row.key for row in rows(engine, "SELECT key FROM platform_settings")}
    removed = {
        "pattern_tagging_prompt",
        "pattern_keeping_prompt",
        "agenda_size",
        "familiarity_conversations",
        "exploration_wait_days",
    }
    assert keys & removed == set()
    assert stored_setting(engine, "curiosity_wait_again_days") == 4
    for key in ("casual_planner_prompt", "curiosity_keeping_prompt"):
        assert stored_setting(engine, key) == seeded_settings[key]
    assert stored_setting(engine, "portrait_prompt") == ADMIN_PORTRAIT_PROMPT
    assert "Kept the stored portrait_prompt" in caplog.text
    assert "Removed the stored pattern_tagging_prompt" in caplog.text
    assert ADMIN_TAGGING_PROMPT in caplog.text
    assert "pattern_keeping_prompt" in caplog.text


def test_the_users_old_switches_and_the_pattern_features_go(
    engine: Engine, database_url: str
) -> None:
    user_id = set_up_at_0130(engine, database_url)

    [changed] = rows(
        engine,
        f"SELECT settings_changed_in_chat FROM users WHERE id = '{user_id}'",  # noqa: S608
    )
    assert set(changed.settings_changed_in_chat) == {"directness"}
    assert rows(engine, "SELECT feature FROM feature_switches") == []
    columns = {
        row.column_name
        for row in rows(
            engine,
            "SELECT column_name FROM information_schema.columns "
            "WHERE table_name = 'users'",
        )
    }
    assert {"familiarity", "contested_gathering_enabled"} & columns == set()


def test_the_two_evals_go_and_an_unedited_agenda_case_goes(
    engine: Engine, database_url: str, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.WARNING):
        set_up_at_0130(engine, database_url)

    keys = {row.key for row in rows(engine, "SELECT key FROM eval_cases")}
    assert "a-tagging-case" not in keys
    assert "agenda-unclear-story-asked" not in keys
    assert "agenda-counter-test-asked" in keys
    assert "Kept the stored Eval Case agenda-counter-test-asked" in caplog.text
    assert "Removed the Eval Case a-tagging-case" in caplog.text
    [run] = rows(engine, "SELECT evals, cases_snapshot FROM eval_runs")
    assert run.evals == ["understanding"]
    assert [case["key"] for case in run.cases_snapshot] == ["an-understanding-case"]


def test_the_new_tables_have_the_detailed_erd_shape(
    engine: Engine, database_url: str
) -> None:
    set_up_at_0130(engine, database_url)

    def columns(table: str) -> list[str]:
        return [
            row.column_name
            for row in rows(
                engine,
                "SELECT column_name FROM information_schema.columns "
                f"WHERE table_name = '{table}' ORDER BY ordinal_position",  # noqa: S608
            )
        ]

    assert columns("observations") == [
        "id",
        "user_id",
        "message_id",
        "type",
        "description",
        "situation",
        "behaviour",
        "thought",
        "emotion",
        "outcome",
        "source_excerpt",
        "embedding",
        "occurred_at",
        "created_at",
        "occasion",
        "occasion_judged",
        "conversation_id",
        "same_occasion_as",
    ]
    assert columns("patterns") == [
        "id",
        "user_id",
        "name",
        "description",
        "situation",
        "response",
        "reported_outcome",
        "status",
        "embedding",
        "first_observed_at",
        "last_observed_at",
        "created_at",
        "updated_at",
        "formulation_checked_at",
        "from_lead",
    ]
    assert columns("pattern_evidence") == [
        "id",
        "pattern_id",
        "observation_id",
        "stance",
        "reasoning",
        "created_at",
    ]
    assert {"formulation_id", "knowledge_version_id"} <= set(columns("curiosities"))
    old_tables = {
        "pattern_types",
        "explorations",
        "thought_experiments",
        "predictions",
        "unmatched_entries",
        "patterns_in_mind",
    }
    tables = {
        row.table_name
        for row in rows(
            engine,
            "SELECT table_name FROM information_schema.tables "
            "WHERE table_schema = 'public'",
        )
    }
    assert old_tables & tables == set()
