"""Mark again for the backfill every processed Conversation with no Observation.

The first backfill (migration 0136) cleared a Conversation's mark before its
work, so the Conversations being worked on when the backend restarted lost
their backfill (intelligence-engine issue 12). This marks again every
processed Conversation none of whose messages has an Observation. One that
really had nothing meaningful gets one Observation call again, and nothing
is duplicated.

Revision ID: 0137
Revises: 0136
Create Date: 2026-12-04
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0137"
down_revision: str | None = "0136"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Mark again the processed Conversations with no Observation."""
    op.execute(
        """
        UPDATE conversations c SET awaits_intelligence_backfill = true
        WHERE c.processed_at IS NOT NULL
            AND NOT c.awaits_intelligence_backfill
            AND NOT EXISTS (
                SELECT 1 FROM observations o
                JOIN conversation_messages m ON m.id = o.message_id
                WHERE m.conversation_id = c.id
            )
        """
    )


def downgrade() -> None:
    """Nothing to undo: the marks are cleared as the backfill runs."""
