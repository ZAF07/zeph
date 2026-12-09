from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import Engine

from companion.adapters.postgres.database import migrate, seed_platform_settings
from tests.conftest import SEED_FILE
from tests.test_curiosity_goals import store_prompts
from tests.test_photo_viewing import stored_setting
from tests.test_understanding_migrations import downgrade_to

SEED_PROMPTS_BEFORE_0122 = Path(__file__).parent / "seed_prompts_before_0122"


def test_the_migration_reloads_the_casual_planner_prompt_where_unedited(
    engine: Engine, database_url: str, seeded_settings: dict[str, Any]
) -> None:
    downgrade_to(database_url, "0121")
    try:
        store_prompts(
            engine,
            {
                "reply_plan_prompt": (
                    SEED_PROMPTS_BEFORE_0122 / "reply_plan_prompt.txt"
                ).read_text()
            },
        )
    finally:
        migrate(database_url)
    seed_platform_settings(engine, SEED_FILE)

    assert (
        stored_setting(engine, "casual_planner_prompt")
        == seeded_settings["casual_planner_prompt"]
    )


def test_the_migration_keeps_a_casual_planner_prompt_an_admin_edited(
    engine: Engine, database_url: str
) -> None:
    downgrade_to(database_url, "0121")
    try:
        store_prompts(engine, {"reply_plan_prompt": "Our own Casual Planner prompt."})
    finally:
        migrate(database_url)
    seed_platform_settings(engine, SEED_FILE)

    assert (
        stored_setting(engine, "casual_planner_prompt")
        == "Our own Casual Planner prompt."
    )


@pytest.mark.parametrize(
    "rule",
    [
        "Underneath every conversation, Zeph holds a learning aim",
        "It needn't show in every reply.",
        "### 8. Hold a learning aim lightly",
        "Practical questions about what they're doing",
        "Ask toward the aim only at an opening",
        "Ask in Zeph's own words, building on what they just said.",
        "Change the aim when the moment changes",
        "Never announce the aim",
        "never chase it",
        "### learning_aim",
        "1. What their message opens up",
        "2. The previous aim, picked back up",
        "3. A due Curiosity.",
        "4. An open Life Thread due for news.",
        '5. "engaging".',
        "Relevance to what they're saying comes first.",
        "earlier in this order matters more",
        "A Curiosity on its last day to ask deserves an opening today",
        "if they already answered it, don't ask it again",
        'Set it as the aim with status "learned"',
        "it comes before a due Curiosity",
        "Each Need's Curiosity rule still holds",
        "asked toward only with listening questions",
        'set it aside with `changed_because` "brushed_off"',
        "When this reply takes an opening to ask toward the learning aim, say "
        "what to ask toward.",
        'never "optionally"',
        "never put Zeph's guess about them in it",
        "the topic itself is painful for them, not a tired evening",
        "they said they're going",
        "A topic winding down is a good moment to ask",
        "10. Did I keep my learning aim in mind and take an opening if there was one?",
        '"learning_aim": {',
        '"changed_because": null',
        "`learning_aim` is an object",
    ],
)
def test_the_seeded_casual_planner_prompt_holds_the_learning_aim_rules(
    seeded_settings: dict[str, Any], rule: str
) -> None:
    assert rule in seeded_settings["casual_planner_prompt"]
