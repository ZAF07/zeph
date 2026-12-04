"""One-time Intelligence Engine backfill: mark the Conversations to learn from again.

Adds `conversations.awaits_intelligence_backfill` and sets it on every
Conversation already processed (intelligence-engine issue 11). Those ended
before the Intelligence Engine existed, so their Observations, Patterns and
Formulations were never written. The scheduled work then runs the Intelligence
Engine on them once, oldest first per User, and clears the mark. A
Conversation ended later is never marked, so the backfill runs only once.

Revision ID: 0136
Revises: 0135
Create Date: 2026-12-04
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0136"
down_revision: str | None = "0135"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Add the mark and set it on every processed Conversation."""
    op.execute(
        """
        ALTER TABLE conversations
            ADD COLUMN awaits_intelligence_backfill boolean NOT NULL DEFAULT false
        """
    )
    op.execute(
        """
        UPDATE conversations SET awaits_intelligence_backfill = true
        WHERE processed_at IS NOT NULL
        """
    )
    op.execute(
        """
        CREATE INDEX ix_conversations_awaits_intelligence_backfill
            ON conversations (user_id, started_at)
            WHERE awaits_intelligence_backfill
        """
    )


def downgrade() -> None:
    """Drop the mark."""
    op.execute("DROP INDEX ix_conversations_awaits_intelligence_backfill")
    op.execute("ALTER TABLE conversations DROP COLUMN awaits_intelligence_backfill")
