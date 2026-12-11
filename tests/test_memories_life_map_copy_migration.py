from sqlalchemy import Engine

from companion.adapters.postgres.database import seed_copy
from tests.conftest import COPY_SEED_FILE
from tests.migration_helpers import rows


def test_the_seed_adds_the_life_map_slots_and_removes_what_helps_you(
    engine: Engine,
) -> None:
    seed_copy(engine, COPY_SEED_FILE)

    keys = {row.key for row in rows(engine, "SELECT key FROM copy_slots")}

    assert {
        "memories.tabs.life_map",
        "memories.tabs.facts",
        "memories.life_map.heading",
        "memories.life_map.unknown",
    } <= keys
    assert not {key for key in keys if key.startswith("memories.helps.")}
    assert not keys & {
        "memories.tabs.helps",
        "memories.tabs.about",
        "memories.tabs.memories",
    }
