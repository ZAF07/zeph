"""Promised Topics on Curiosities.

Moment-to-journey issue 03 (grill Q5, Q6, Q13). A topic the User asked to
come back to, or Zeph agreed to continue, is a Promised Topic: it is raised
first at the next calm Opening.

`curiosities` gets three columns:

- `promised`: whether it is a Promised Topic. False for every Curiosity
  kept before (none is backfilled).
- `raise_from`: the date and time it is raised from, as the clock reads
  where the User is. It has no time zone, so it follows a User who
  travels. Empty means the next chat.
- `promise_put_offs`: how many chats in a row it was raised and put off
  ("not today", or no answer). The second makes it an ordinary Curiosity.

`curiosity_keeping_prompt` reloads from the seed where no Admin edited it,
so the keeping step marks Promised Topics. An edited one is kept and a
warning is logged; merge the Promised Topic rules in by hand.

Revision ID: 0179
Revises: 0178
Create Date: 2026-12-11
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

from companion.adapters.postgres.prompt_reload import reload_prompt_unless_edited

revision: str = "0179"
down_revision: str | None = "0178"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

PREVIOUS_SEED_HASHES = {
    "curiosity_keeping_prompt": (
        "5b69e2240409e8eb23ceaca9250af4fc143065ceb156f739519b26bcc3413a18"
    ),
}


def upgrade() -> None:
    """Add the Promised Topic columns and reload the keeping prompt."""
    op.add_column(
        "curiosities",
        sa.Column("promised", sa.Boolean, nullable=False, server_default=sa.false()),
    )
    op.add_column("curiosities", sa.Column("raise_from", sa.DateTime(timezone=False)))
    op.add_column(
        "curiosities",
        sa.Column("promise_put_offs", sa.Integer, nullable=False, server_default="0"),
    )
    for key, previous_seed_hash in PREVIOUS_SEED_HASHES.items():
        reload_prompt_unless_edited(op.get_bind(), key, previous_seed_hash)


def downgrade() -> None:
    """Drop the Promised Topic columns; the prompt stays as it is."""
    op.drop_column("curiosities", "promise_put_offs")
    op.drop_column("curiosities", "raise_from")
    op.drop_column("curiosities", "promised")
