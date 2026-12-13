"""A Move may explain (journey-manager issue 04, ADR-0051).

Adds each Move's "explains" setting, off for every Move, then turns it on
for Reframe, Offer a perspective and Push, matched by name ignoring case.
Only the setting is written, so an Admin's own wording of those Moves
stays, and a Move an Admin renamed is left off for the Admin to set. An
Understand Stage Plan making a Move that explains must be built on a
knowledge item.

Revision ID: 0190
Revises: 0189
Create Date: 2026-12-13
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0190"
down_revision: str | None = "0189"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

MOVES_THAT_EXPLAIN = ("reframe", "offer a perspective", "push")


def upgrade() -> None:
    """Add each Move's "explains" and turn it on for the Moves that explain."""
    op.add_column(
        "moves",
        sa.Column("explains", sa.Boolean, nullable=False, server_default=sa.false()),
    )
    op.get_bind().execute(
        sa.text("UPDATE moves SET explains = true WHERE lower(name) = ANY(:names)"),
        {"names": list(MOVES_THAT_EXPLAIN)},
    )


def downgrade() -> None:
    """Remove each Move's "explains"."""
    op.drop_column("moves", "explains")
