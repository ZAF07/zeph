"""Pattern noticing works for every User while it is on (ADR-0027).

Users no longer press "Got it" on a Dashboard notice before Zeph keeps
quotes as evidence, so when each User pressed it is no longer stored. The
notice's Copy slots leave with the seed. Only those times are removed; no
quote or other User data is.

Revision ID: 0113
Revises: 0112
Create Date: 2026-12-01
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0113"
down_revision: str | None = "0112"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Remove when each User pressed "Got it" on the Pattern noticing notice."""
    op.drop_column("users", "pattern_noticing_told_at")


def downgrade() -> None:
    """Add back when each User was told about Pattern noticing, all untold."""
    op.add_column(
        "users",
        sa.Column("pattern_noticing_told_at", sa.DateTime(timezone=True)),
    )
