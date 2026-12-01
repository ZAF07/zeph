import json
from typing import Any

from sqlalchemy import Engine, text

from companion.adapters.postgres.database import migrate, seed_platform_settings
from tests.conftest import SEED_FILE
from tests.test_curiosity_goals import seed_prompt_before_0118
from tests.test_photo_viewing import stored_setting
from tests.test_understanding_migrations import downgrade_to

NATURAL_ASKING = "When you ask for another story, or about something the Agenda"
AGENDA_LINE_NOW = "(the Agenda: Patterns Zeph has noticed or suspects,"
AGENDA_LINE_BEFORE = "(the Agenda: suspected Patterns,"
CHANGED_CASE = "agenda-not-asked-after-asked-to-drop"


def prompt_before(seeded_settings: dict[str, Any]) -> str:
    """The Reply Plan seed prompt as it was before natural asking was added.

    It is worked out from the seed as it was before migration 0118, kept in
    `tests/seed_prompts_before_0118`, so later seed changes don't change it.
    """
    prompt = seed_prompt_before_0118("reply_plan_prompt")
    start = prompt.index("  " + NATURAL_ASKING)
    end = prompt.index("point to one moment instead.\n", start) + len(
        "point to one moment instead.\n"
    )
    return (prompt[:start] + prompt[end:]).replace(
        AGENDA_LINE_NOW + " what it still needs to learn about each",
        AGENDA_LINE_BEFORE + " what it still needs to learn about each",
    )


def store_old_seed_case(engine: Engine, key: str, edited: bool) -> None:
    """Store an Understanding seed Eval Case with old content.

    Args:
        engine: The test database.
        key: The case's key.
        edited: Whether an Admin edited it.
    """
    with engine.begin() as connection:
        connection.execute(
            text("DELETE FROM eval_cases WHERE key = :key"), {"key": key}
        )
        connection.execute(
            text(
                "INSERT INTO eval_cases (key, eval, content, edited, "
                "created_at, updated_at) VALUES (:key, 'understanding', "
                "CAST(:content AS JSONB), :edited, now(), now())"
            ),
            {
                "key": key,
                "content": json.dumps({"messages": [{"text": "old case"}]}),
                "edited": edited,
            },
        )


def store_before(engine: Engine, prompt: str, case_edited: bool) -> None:
    """Store the Reply Plan prompt and a changed seed Eval Case as given.

    Args:
        engine: The test database.
        prompt: The Reply Plan prompt to store.
        case_edited: Whether an Admin edited the changed case.
    """
    with engine.begin() as connection:
        connection.execute(
            text(
                "UPDATE platform_settings SET value = to_jsonb(CAST(:value AS TEXT)) "
                "WHERE key = 'reply_plan_prompt'"
            ),
            {"value": prompt},
        )
    store_old_seed_case(engine, CHANGED_CASE, case_edited)


def case_stored(engine: Engine) -> bool:
    """Whether the changed seed Eval Case is still stored."""
    with engine.begin() as connection:
        return (
            connection.execute(
                text("SELECT 1 FROM eval_cases WHERE key = :key"),
                {"key": CHANGED_CASE},
            ).first()
            is not None
        )


def test_the_previous_seed_prompt_and_case_are_reloaded(
    engine: Engine, database_url: str, seeded_settings: dict[str, Any]
) -> None:
    before = prompt_before(seeded_settings)
    assert NATURAL_ASKING not in before
    downgrade_to(database_url, "0114")
    try:
        store_before(engine, before, case_edited=False)
    finally:
        migrate(database_url)
    seed_platform_settings(engine, SEED_FILE)

    assert (
        stored_setting(engine, "reply_plan_prompt")
        == (seeded_settings["reply_plan_prompt"])
    )
    assert not case_stored(engine)


def test_an_admins_edited_prompt_and_case_are_kept(
    engine: Engine, database_url: str
) -> None:
    downgrade_to(database_url, "0114")
    try:
        store_before(engine, "Our own Reply Plan prompt.", case_edited=True)
    finally:
        migrate(database_url)
    seed_platform_settings(engine, SEED_FILE)

    assert stored_setting(engine, "reply_plan_prompt") == "Our own Reply Plan prompt."
    assert case_stored(engine)


def test_the_reply_plan_prompt_asks_naturally_and_never_says_you_tend_to(
    seeded_settings: dict[str, Any],
) -> None:
    prompt = seeded_settings["reply_plan_prompt"]

    assert "build on a specific moment they told you" in prompt
    assert "Never a run of direct questions one after another" in prompt
    assert 'Never say "you tend to…", "you always…"' in prompt
