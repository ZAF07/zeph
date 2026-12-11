from typing import Any

from sqlalchemy import Engine

from companion.adapters.postgres.database import seed_platform_settings
from tests.conftest import SEED_FILE
from tests.test_photo_viewing import stored_setting


def test_the_start_invitation_lines_come_back_from_the_seed(
    engine: Engine, seeded_settings: dict[str, Any]
) -> None:
    seed_platform_settings(engine, SEED_FILE)

    for key in ("invitation_lines_start_reflect", "invitation_lines_start_act"):
        assert stored_setting(engine, key) == seeded_settings[key]
        assert seeded_settings[key]
