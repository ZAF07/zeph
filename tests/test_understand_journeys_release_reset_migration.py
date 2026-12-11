from typing import Any

from sqlalchemy import Engine

from companion.adapters.postgres.database import seed_platform_settings
from tests.conftest import SEED_FILE
from tests.test_curiosity_goals import store_prompts
from tests.test_photo_viewing import stored_setting


def test_an_admin_edit_to_exit_criteria_survives_reseeding(
    engine: Engine, seeded_settings: dict[str, Any]
) -> None:
    assert "that's me" in seeded_settings["exit_criteria_recognise"]
    store_prompts(engine, {"exit_criteria_recognise": "Our own criteria."})

    seed_platform_settings(engine, SEED_FILE)

    assert stored_setting(engine, "exit_criteria_recognise") == "Our own criteria."
