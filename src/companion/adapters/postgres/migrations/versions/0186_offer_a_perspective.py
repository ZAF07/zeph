"""Offer a perspective, a tighter Mirror, and ideas said at any Understand step.

Knowledge-led-replies issue 03, ADR-0050. Adds the Move Offer a perspective
last in the order, when the platform has Moves but none by that name,
ignoring case; a fresh install gets it when the seed loads. Every Need that
rules out Reframe rules it out too. Mirror's "when it fits" gains "repeating
their words back is not a Mirror" only where it still matches the old seed
word for word. The stored Understand Moves setting gains the Move unless it
lists it already, so an Admin's own list stays. The Understand Stage
Planner prompt (say the substance; a practice only explains; only the
possible reason's own item waits for Share's yes) is reloaded where no Admin
edited it. The rows are written out here, so later seed changes don't
change what this migration does.

Revision ID: 0186
Revises: 0185
Create Date: 2026-12-11
"""

from collections.abc import Sequence
from uuid import uuid4

import sqlalchemy as sa
from alembic import op

from companion.adapters.postgres.prompt_reload import reload_prompt_unless_edited

revision: str = "0186"
down_revision: str | None = "0185"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

OFFER_A_PERSPECTIVE = {
    "name": "Offer a perspective",
    "when_it_fits": (
        "They are working something out, and a fitting idea would let them see "
        "it from another side."
    ),
    "how_to_do_it": (
        "Say what the idea means for their situation in a line or two, in their "
        "words, as a way of looking at it, not a verdict. No jargon. Leave it "
        "with them."
    ),
}
RULED_OUT_LIKE = "Reframe"
OLD_MIRROR_WHEN_IT_FITS = (
    "You can see a pattern in what they say or have said before that they may "
    "not have noticed, and pointing it out would help them see themselves."
)
NEW_MIRROR_WHEN_IT_FITS = (
    f"{OLD_MIRROR_WHEN_IT_FITS} Repeating their words back is not a Mirror."
)
UNDERSTAND_MOVES_KEY = "understand_stage_moves"
PROMPT_KEY = "understand_stage_planner_prompt"
PREVIOUS_SEED_HASH = "df8451153fba6752a39687811d9ff9d2585fe67ce3e812447febf0386ddc7bb6"


def upgrade() -> None:
    """Add the Move, tighten Mirror, offer it at Understand, reload the prompt."""
    connection = op.get_bind()
    has_moves = connection.execute(
        sa.text("SELECT EXISTS (SELECT 1 FROM moves)")
    ).scalar()
    has_it = connection.execute(
        sa.text("SELECT EXISTS (SELECT 1 FROM moves WHERE lower(name) = :name)"),
        {"name": OFFER_A_PERSPECTIVE["name"].lower()},
    ).scalar()
    if has_moves and not has_it:
        add_offer_a_perspective(connection)
    connection.execute(
        sa.text(
            "UPDATE moves SET when_it_fits = :new "
            "WHERE lower(name) = 'mirror' AND when_it_fits = :old"
        ),
        {"new": NEW_MIRROR_WHEN_IT_FITS, "old": OLD_MIRROR_WHEN_IT_FITS},
    )
    offer_at_understand(connection)
    reload_prompt_unless_edited(connection, PROMPT_KEY, PREVIOUS_SEED_HASH)


def add_offer_a_perspective(connection: sa.Connection) -> None:
    """Add Offer a perspective last, ruled out wherever Reframe is.

    Args:
        connection: The migration's connection.
    """
    move_id = uuid4()
    connection.execute(
        sa.text(
            "INSERT INTO moves (id, name, when_it_fits, how_to_do_it, sort_order, "
            "asks_a_question) SELECT :id, :name, :when_it_fits, :how_to_do_it, "
            "max(sort_order) + 1, false FROM moves"
        ),
        {**OFFER_A_PERSPECTIVE, "id": move_id},
    )
    connection.execute(
        sa.text(
            "INSERT INTO need_ruled_out_moves (need_id, move_id) "
            "SELECT r.need_id, :move_id FROM need_ruled_out_moves r "
            "JOIN moves m ON m.id = r.move_id WHERE lower(m.name) = lower(:like)"
        ),
        {"move_id": move_id, "like": RULED_OUT_LIKE},
    )


def offer_at_understand(connection: sa.Connection) -> None:
    """Add the Move to the stored Understand Moves list, unless it is there.

    A list not stored yet is left to the seed.

    Args:
        connection: The migration's connection.
    """
    connection.execute(
        sa.text(
            "UPDATE platform_settings "
            "SET value = value || to_jsonb(CAST(:name AS text)) "
            "WHERE key = :key AND jsonb_typeof(value) = 'array' AND NOT EXISTS ("
            "SELECT 1 FROM jsonb_array_elements_text(value) AS listed(name) "
            "WHERE lower(listed.name) = lower(:name))"
        ),
        {"name": OFFER_A_PERSPECTIVE["name"], "key": UNDERSTAND_MOVES_KEY},
    )


def downgrade() -> None:
    """Leave the Move, the wording, the setting and a reloaded prompt in place."""
