"""The Casual Planner takes every Opening; no fixed gap between Curiosities.

Moment-to-journey issue 04 (ADR-0049). The Casual Planner's prompt gets the
Opening definition and prod examples the Director has, the rewritten
Learning Aim rule (ask toward the aim at every Opening unless a listed
reason holds), the `opening` field and the rule for a Life Map Curiosity
that waited long enough. The Check-in prompt is told that "Zeph didn't send
one" was Zeph's own choice. Each prompt is reloaded where no Admin edited
it; an edited one is kept and a warning is logged, to merge by hand.

The fixed gap between Curiosities is gone, so its settings are deleted
(their stored values are logged first): `curiosity_replies_between`, its
gentle and direct ones, and `curiosity_back_off_days`, which only doubled
that gap. Backing off after brush-offs in a row stays
(`curiosity_brush_offs_to_back_off`). The new `life_map_chats_to_wait` loads
from the seed.

Revision ID: 0180
Revises: 0179
Create Date: 2026-12-11
"""

import logging
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

from companion.adapters.postgres.prompt_reload import reload_prompt_unless_edited

revision: str = "0180"
down_revision: str | None = "0179"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

logger = logging.getLogger(__name__)

RETIRED_SETTINGS = (
    "curiosity_replies_between",
    "curiosity_replies_between_gentle",
    "curiosity_replies_between_direct",
    "curiosity_back_off_days",
)
PREVIOUS_SEED_HASHES = {
    "casual_planner_prompt": (
        "1643dc4941fd7ea40534cdc723542bc0fcc3ff1443d79b0222877dec45c9646b"
    ),
    "check_in_prompt": (
        "79fb9bdf7da909f126826b299ba269e1656fb5049d7ffdc3b9b2affed1b883cd"
    ),
}


def upgrade() -> None:
    """Delete the fixed-gap settings and reload the prompts no Admin edited."""
    connection = op.get_bind()
    for key in RETIRED_SETTINGS:
        stored = connection.execute(
            sa.text("SELECT value FROM platform_settings WHERE key = :key"),
            {"key": key},
        ).scalar_one_or_none()
        if stored is not None:
            logger.warning("Deleting the retired setting %s; it held: %s", key, stored)
        connection.execute(
            sa.text("DELETE FROM platform_settings WHERE key = :key"), {"key": key}
        )
    for key, previous_seed_hash in PREVIOUS_SEED_HASHES.items():
        reload_prompt_unless_edited(connection, key, previous_seed_hash)


def downgrade() -> None:
    """Nothing to undo: reloaded prompts stay and the deleted settings are gone."""
