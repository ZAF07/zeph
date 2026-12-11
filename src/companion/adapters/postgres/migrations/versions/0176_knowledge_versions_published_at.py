"""Knowledge versions record when they went live.

Intelligence-engine issue 13. `published_at` is set by the database when a
version is published, so a Pattern checked before new knowledge went live is
checked again even when the knowledge was approved hours earlier.
`reviewed_at` stays as the approval record. Existing published versions get
the later of their approval and writing times: a later time can only cause
an extra re-check, never a missed one.

Revision ID: 0176
Revises: 0175
Create Date: 2026-12-11
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0176"
down_revision: str | None = "0175"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

KEEP_PUBLISHED = "knowledge_versions_published_are_kept"


def upgrade() -> None:
    """Add `published_at` and fill it for the versions published now.

    The trigger that keeps published versions unchanged is off while they
    are filled.
    """
    op.add_column(
        "knowledge_versions",
        sa.Column("published_at", sa.DateTime(timezone=True)),
    )
    op.execute(f"ALTER TABLE knowledge_versions DISABLE TRIGGER {KEEP_PUBLISHED}")
    op.execute(
        "UPDATE knowledge_versions "
        "SET published_at = greatest(reviewed_at, created_at) "
        "WHERE status = 'published'"
    )
    op.execute(f"ALTER TABLE knowledge_versions ENABLE TRIGGER {KEEP_PUBLISHED}")


def downgrade() -> None:
    """Drop `published_at`."""
    op.drop_column("knowledge_versions", "published_at")
