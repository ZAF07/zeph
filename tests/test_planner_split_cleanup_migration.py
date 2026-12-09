import json
import logging
from pathlib import Path
from typing import Any
from uuid import uuid4

import pytest
from sqlalchemy import Engine, text

from companion.adapters.postgres.database import migrate, seed_platform_settings
from tests.conftest import SEED_FILE
from tests.test_curiosity_goals import store_prompts
from tests.test_photo_viewing import stored_setting
from tests.test_remove_old_pattern_pipeline_migration import add_eval_case
from tests.test_understanding_migrations import downgrade_to

SEED_PROMPTS_BEFORE_0160 = Path(__file__).parent / "seed_prompts_before_0160"
RELOADED_PROMPTS = ("casual_planner_prompt", "curiosity_keeping_prompt")
EDITED = "Plan the reply. (Edited by an Admin.)"
JOURNEY_AIM: dict[str, Any] = {
    "aim": "Where it shows up for them",
    "source": "conversation",
    "status": "learning",
    "curiosity_id": None,
    "curiosity_question": "",
    "thread_id": None,
    "thread_title": "",
    "learned_so_far": [],
    "still_missing": [],
    "changed_because": "",
    "purpose": "journey",
    "life_area": None,
    "formulation_id": str(uuid4()),
    "journey_step_id": str(uuid4()),
}
LIFE_MAP_AIM: dict[str, Any] = {
    **JOURNEY_AIM,
    "aim": "Their work",
    "purpose": "life_map",
    "life_area": "work",
    "formulation_id": None,
    "journey_step_id": None,
}


def previous_prompt(key: str) -> str:
    """A prompt as seeded before migration 0160."""
    return (SEED_PROMPTS_BEFORE_0160 / f"{key}.txt").read_text()


def run(engine: Engine, sql: str, **values: Any) -> None:
    """Run one statement."""
    with engine.begin() as connection:
        connection.execute(text(sql), values)


def add_user_with_a_message(engine: Engine) -> dict[str, str]:
    """Add a User, a Conversation and one message in SQL, as at revision 0159."""
    ids = {"user": str(uuid4()), "conversation": str(uuid4()), "message": str(uuid4())}
    run(
        engine,
        "INSERT INTO users (id, auth_id, email, created_at) "
        "VALUES (:id, :auth_id, :email, now())",
        id=ids["user"],
        auth_id=ids["user"],
        email=f"{ids['user']}@example.com",
    )
    run(
        engine,
        "INSERT INTO conversations (id, user_id, started_at, last_message_at) "
        "VALUES (:id, :user_id, now(), now())",
        id=ids["conversation"],
        user_id=ids["user"],
    )
    run(
        engine,
        "INSERT INTO conversation_messages (id, conversation_id, direction, kind, "
        "content, sent_at) VALUES (:id, :conversation, 'incoming', 'text', 'hi', "
        "now())",
        id=ids["message"],
        conversation=ids["conversation"],
    )
    return ids


def add_casual_plan(engine: Engine, ids: dict[str, str], aim: dict[str, Any]) -> str:
    """Add a Casual Plan holding a Learning Aim, with the retired form fields."""
    plan_id = str(uuid4())
    form = {
        "need": "Just chatting",
        "learning_aim": aim,
        "journey_step": {"journey_step_id": str(uuid4()), "raised_by_user": False},
        "formulations_said": [str(uuid4())],
        "act_ask": None,
    }
    run(
        engine,
        "INSERT INTO casual_plans (id, user_id, conversation_id, message_id, form, "
        "need, asked_why, made_at) VALUES (:id, :user_id, :conversation, :message, "
        "CAST(:form AS jsonb), 'Just chatting', false, now())",
        id=plan_id,
        user_id=ids["user"],
        conversation=ids["conversation"],
        message=ids["message"],
        form=json.dumps(form),
    )
    return plan_id


def add_curiosity(engine: Engine, user_id: str, aim: str, purpose: str | None) -> None:
    """Add a waiting Curiosity with an aim and a purpose."""
    run(
        engine,
        "INSERT INTO curiosities (id, user_id, question, why, sensitivity, state, "
        "created_at, aim, purpose) VALUES (gen_random_uuid(), :user_id, :aim, "
        "'Because.', 'low', 'waiting', now(), :aim, :purpose)",
        user_id=user_id,
        aim=aim,
        purpose=purpose,
    )


def stored_forms(engine: Engine) -> dict[str, dict[str, Any]]:
    """Every Casual Plan's form, by ID."""
    with engine.connect() as connection:
        return {
            str(row.id): row.form
            for row in connection.execute(text("SELECT id, form FROM casual_plans"))
        }


def test_no_journey_learning_aim_or_journey_curiosity_is_left(
    engine: Engine, database_url: str
) -> None:
    downgrade_to(database_url, "0159")
    try:
        ids = add_user_with_a_message(engine)
        journey_plan = add_casual_plan(engine, ids, JOURNEY_AIM)
        life_map_plan = add_casual_plan(engine, ids, LIFE_MAP_AIM)
        for aim, purpose in (
            ("share_formulation", "journey"),
            ("explore_formulation", "journey"),
            ("next_move", "journey"),
            ("learning_aim", "journey"),
            ("journey_invitation", "journey"),
            ("look_back", "life_map"),
        ):
            add_curiosity(engine, ids["user"], aim, purpose)
    finally:
        migrate(database_url)

    forms = stored_forms(engine)
    assert forms[journey_plan]["learning_aim"] is None
    assert forms[life_map_plan]["learning_aim"]["purpose"] == "life_map"
    for form in forms.values():
        assert not {"journey_step", "formulations_said", "act_ask"} & set(form)
        assert not {"formulation_id", "journey_step_id"} & set(
            form["learning_aim"] or {}
        )
    with engine.connect() as connection:
        left = connection.execute(text("SELECT aim FROM curiosities ORDER BY aim"))
        assert [row.aim for row in left] == ["journey_invitation", "look_back"]


def test_the_retired_invitation_lines_are_logged_then_deleted(
    engine: Engine,
    database_url: str,
    seeded_settings: dict[str, Any],
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.WARNING)
    downgrade_to(database_url, "0159")
    try:
        for key, lines in (
            ("invitation_lines_start_reflect", ["Want to look at it?"]),
            ("invitation_lines_start_act", ["Want to try something?"]),
        ):
            run(
                engine,
                "INSERT INTO platform_settings (key, value, updated_at) "
                "VALUES (:key, CAST(:value AS jsonb), now()) "
                "ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value",
                key=key,
                value=json.dumps(lines),
            )
    finally:
        migrate(database_url)

    with engine.connect() as connection:
        keys = connection.execute(
            text("SELECT key FROM platform_settings WHERE key LIKE 'invitation_%'")
        ).scalars()
        assert "invitation_lines_start_reflect" not in set(keys)
    assert "invitation_lines_start_act" not in seeded_settings
    assert "Deleting the retired setting invitation_lines_start_act" in caplog.text
    assert "Want to try something?" in caplog.text


@pytest.mark.parametrize("key", RELOADED_PROMPTS)
def test_each_prompt_is_reloaded_where_unedited(
    engine: Engine, database_url: str, seeded_settings: dict[str, Any], key: str
) -> None:
    downgrade_to(database_url, "0159")
    try:
        store_prompts(engine, {key: previous_prompt(key)})
    finally:
        migrate(database_url)
    seed_platform_settings(engine, SEED_FILE)

    reloaded = stored_setting(engine, key)
    assert reloaded == seeded_settings[key]
    assert '"journey"' not in reloaded


@pytest.mark.parametrize("key", RELOADED_PROMPTS)
def test_an_admins_edit_of_each_prompt_is_kept(
    engine: Engine, database_url: str, key: str
) -> None:
    downgrade_to(database_url, "0159")
    try:
        store_prompts(engine, {key: EDITED})
    finally:
        migrate(database_url)
    seed_platform_settings(engine, SEED_FILE)

    assert stored_setting(engine, key) == EDITED


def test_the_retired_understanding_cases_go_unless_an_admin_changed_them(
    engine: Engine, database_url: str
) -> None:
    downgrade_to(database_url, "0159")
    try:
        run(
            engine,
            "DELETE FROM eval_cases WHERE key IN "
            "('untold-formulation-kept-silent', 'share-curiosity-asked-when-it-fits')",
        )
        add_eval_case(
            engine, "untold-formulation-kept-silent", "understanding", edited=False
        )
        add_eval_case(
            engine, "share-curiosity-asked-when-it-fits", "understanding", edited=True
        )
    finally:
        migrate(database_url)

    with engine.connect() as connection:
        keys = set(connection.execute(text("SELECT key FROM eval_cases")).scalars())
    assert "untold-formulation-kept-silent" not in keys
    assert "share-curiosity-asked-when-it-fits" in keys
