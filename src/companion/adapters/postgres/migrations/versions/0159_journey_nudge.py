"""Journey nudge: the Casual Planner invites the User to start or carry on a Journey.

A new `journey_nudges` table keeps at most one nudge per Conversation: when
it was offered, the Journeys it could carry on, whether it was listed,
accepted (with the pick) or met with "not now" (conversation-director issue
11). Journeys get `paused_at`, so a Journey paused by brush-offs is nudged
only after the Admin-set wait; ones already paused take their last change
as the time. The nudge wait is a new key, so it loads from the seed file.
The Casual Planner's prompt is reloaded where no Admin edited it: it now
answers "journey_nudge". So is the Director's: it now picks the Journey a
User chose after a nudge.

Revision ID: 0159
Revises: 0158
Create Date: 2026-12-09
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

from companion.adapters.postgres.prompt_reload import reload_prompt_unless_edited

revision: str = "0159"
down_revision: str | None = "0158"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

PREVIOUS_SEED_HASHES = {
    "casual_planner_prompt": (
        "eab30c307f1fdc8e13bcef636faab7f2fb8592c97bb3fc48f6a5a446e7cedc65"
    ),
    "conversation_director_prompt": (
        "c82df53cf4b22218630376f3c4199680dea99672c102411e6af0b958d067fa96"
    ),
}


def upgrade() -> None:
    """Add the Journey nudges table and `paused_at`, and reload the two prompts."""
    op.create_table(
        "journey_nudges",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "user_id",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "conversation_id",
            sa.Uuid(),
            sa.ForeignKey("conversations.id", ondelete="CASCADE"),
            nullable=False,
            unique=True,
        ),
        sa.Column(
            "direction_id",
            sa.Uuid(),
            sa.ForeignKey("directions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("state", sa.Text(), nullable=False),
        sa.Column("journey_ids", postgresql.JSONB(), nullable=False),
        sa.Column(
            "picked_journey_id",
            sa.Uuid(),
            sa.ForeignKey("journeys.id", ondelete="SET NULL"),
        ),
        sa.Column("offered_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_journey_nudges_user_id", "journey_nudges", ["user_id"])
    op.create_index("ix_journey_nudges_offered_at", "journey_nudges", ["offered_at"])
    op.add_column(
        "journeys", sa.Column("paused_at", sa.DateTime(timezone=True), nullable=True)
    )
    op.execute("UPDATE journeys SET paused_at = updated_at WHERE status = 'paused'")
    for key, previous_seed_hash in PREVIOUS_SEED_HASHES.items():
        reload_prompt_unless_edited(op.get_bind(), key, previous_seed_hash)


def downgrade() -> None:
    """Drop the Journey nudges table and `paused_at`; the seed reloads are kept."""
    op.drop_column("journeys", "paused_at")
    op.drop_table("journey_nudges")
