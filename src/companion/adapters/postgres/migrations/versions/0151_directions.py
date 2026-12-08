"""Direction records for the Conversation Director.

Adds `directions`: the Direction set for each answered Message (Casual, or
a stage with its Journey), with the reason, how many replies in a row it
was held, the drift count and whether the Director's call ran
(conversation-director issue 03, ADR-0044). It goes with its Message, its
Conversation and its User; a deleted Journey leaves the record with no
Journey. The Director's prompt, model and thinking settings are new keys, so
they load from the seed file.

Revision ID: 0151
Revises: 0150
Create Date: 2026-12-08
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0151"
down_revision: str | None = "0150"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Create the Direction records table."""
    op.create_table(
        "directions",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "position", sa.BigInteger(), sa.Identity(), nullable=False, unique=True
        ),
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
        ),
        sa.Column(
            "message_id",
            sa.Uuid(),
            sa.ForeignKey("conversation_messages.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("direction", sa.Text(), nullable=False),
        sa.Column(
            "journey_id",
            sa.Uuid(),
            sa.ForeignKey("journeys.id", ondelete="SET NULL"),
        ),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("turns_held", sa.Integer(), nullable=False),
        sa.Column("drift_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("asked_director", sa.Boolean(), nullable=False),
        sa.Column("made_at", sa.DateTime(timezone=True), nullable=False),
    )
    for column in ("user_id", "conversation_id", "message_id", "journey_id"):
        op.create_index(f"ix_directions_{column}", "directions", [column])


def downgrade() -> None:
    """Drop the Direction records table."""
    op.drop_table("directions")
