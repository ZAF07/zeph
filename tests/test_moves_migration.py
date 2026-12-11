from pathlib import Path

from sqlalchemy import Engine, text

from companion.adapters.postgres.database import seed_moves
from tests.conftest import MOVES_SEED_FILE, NEEDS_SEED_FILE
from tests.test_moves import (
    STARTER_MOVES,
    stored_rule_outs,
)


def move_names(engine: Engine) -> list[str]:
    """The stored Moves' names, in order."""
    with engine.connect() as connection:
        return list(
            connection.execute(text("SELECT name FROM moves ORDER BY sort_order"))
            .scalars()
            .all()
        )


def test_seeding_adds_nothing_once_moves_exist(engine: Engine) -> None:
    with engine.begin() as connection:
        connection.execute(text("DELETE FROM moves WHERE name = 'Push'"))

    seed_moves(engine, MOVES_SEED_FILE, NEEDS_SEED_FILE)

    assert move_names(engine) == [name for name in STARTER_MOVES if name != "Push"]
    assert "Push" not in stored_rule_outs(engine)["Be heard"]


def test_seeding_reads_whether_a_move_asks_a_question(
    engine: Engine, tmp_path: Path
) -> None:
    with engine.begin() as connection:
        connection.execute(text("TRUNCATE moves CASCADE"))
    moves_seed_file = tmp_path / "moves.yaml"
    moves_seed_file.write_text(
        "- name: Wonder\n"
        "  when_it_fits: They mention their day.\n"
        "  how_to_do_it: Ask one light question.\n"
        "  asks_a_question: true\n"
        "- name: Cheer\n"
        "  when_it_fits: Good news.\n"
        "  how_to_do_it: Cheer them on.\n"
    )
    needs_seed_file = tmp_path / "needs.yaml"
    needs_seed_file.write_text("[]\n")

    seed_moves(engine, moves_seed_file, needs_seed_file)

    with engine.connect() as connection:
        ticked = dict(
            connection.execute(text("SELECT name, asks_a_question FROM moves")).all()
        )
    assert ticked == {"Wonder": True, "Cheer": False}
