"""The Knowledge Fit Check reads a card for every published item.

Knowledge-led-replies issue 02 (ADR-0050). The Fit Check prompt is told it
reads what the User is going through ("They mean", their texts just before
and their latest message) and a card for every item, of any type. The Casual
Planner's knowledge paragraphs say its entries were picked that way. Each
prompt is reloaded where no Admin edited it; an edited one is kept and a
warning is logged, to merge by hand.

Search no longer feeds the Casual Fit Check, so `knowledge_stand_out_points`
has nothing to do and is deleted (its stored value is logged first). The new
`knowledge_cards_trim_past` loads from the seed.

Revision ID: 0185
Revises: 0184
Create Date: 2026-12-11
"""

import logging
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

from companion.adapters.postgres.prompt_reload import reload_prompt_unless_edited

revision: str = "0185"
down_revision: str | None = "0184"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

logger = logging.getLogger(__name__)

RETIRED_SETTING = "knowledge_stand_out_points"
PREVIOUS_SEED_HASHES = {
    "knowledge_fit_check_prompt": (
        "0af72a2e844dbe551b248bb48d6c05468ab26b874ecf89967a358518836e0a96"
    ),
    "casual_planner_prompt": (
        "6033577bef1e658fdd23af1358a88d99be18ccfe17689c600fdca73e9b673c19"
    ),
}


def upgrade() -> None:
    """Delete the stand-out setting and reload the prompts no Admin edited."""
    connection = op.get_bind()
    stored = connection.execute(
        sa.text("SELECT value FROM platform_settings WHERE key = :key"),
        {"key": RETIRED_SETTING},
    ).scalar_one_or_none()
    if stored is not None:
        logger.warning(
            "Deleting the retired setting %s; it held: %s", RETIRED_SETTING, stored
        )
    connection.execute(
        sa.text("DELETE FROM platform_settings WHERE key = :key"),
        {"key": RETIRED_SETTING},
    )
    for key, previous_seed_hash in PREVIOUS_SEED_HASHES.items():
        reload_prompt_unless_edited(connection, key, previous_seed_hash)


def downgrade() -> None:
    """Nothing to undo: reloaded prompts stay and the deleted setting is gone."""
