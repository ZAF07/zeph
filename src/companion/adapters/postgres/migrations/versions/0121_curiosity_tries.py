"""Count how many times each Curiosity was asked.

Curiosities get `times_raised`, so the Reply Plan can see how many times one
was tried (ADR-0037). The count was never kept before, so one raised before
(it has a `raised_at`) starts at 1 and the rest at 0. Nothing is deleted.

Revision ID: 0121
Revises: 0120
Create Date: 2026-12-01
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0121"
down_revision: str | None = "0120"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Add the count, at 1 for Curiosities raised before and 0 for the rest."""
    op.add_column(
        "curiosities",
        sa.Column("times_raised", sa.Integer(), nullable=False, server_default="0"),
    )
    op.execute("UPDATE curiosities SET times_raised = 1 WHERE raised_at IS NOT NULL")


def downgrade() -> None:
    """Drop the count."""
    op.drop_column("curiosities", "times_raised")
