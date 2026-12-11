import pytest
from sqlalchemy import Engine, text


@pytest.mark.parametrize("setting", ["fsync", "synchronous_commit", "full_page_writes"])
def test_the_test_postgres_skips_crash_safety_writes(
    engine: Engine, setting: str
) -> None:
    with engine.connect() as connection:
        assert connection.execute(text(f"SHOW {setting}")).scalar() == "off"
