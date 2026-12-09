"""The Understand Stage Planner's forms, and revised Formulations.

Adds `stage_plans`: a Stage Planner's form for each reply on a Journey, kept
with its Journey so the next call on it sees the earlier ones across
Conversations (conversation-director issue 05, ADR-0044, GRILL Q6). It goes
with its Journey and User, and outlives its Message and Conversation, which
Message Retention may delete. Adds `formulations.revised_at` (a
Validate Step Check revised it, which waives the gap between shares) and
`formulations.set_aside_revised_at` (Set aside as revised, ADR-0045). The
Understand Stage Planner's and Step Check's prompts, models and thinking,
and the Understand stage's Moves, are new keys, so they load from the seed
file. Share's Exit criteria are reloaded where no Admin edited them: Share
is reached once the possible reason is said, before they answer, since the
Step Check runs right after that reply is sent.

Revision ID: 0154
Revises: 0153
Create Date: 2026-12-08
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

from companion.adapters.postgres.prompt_reload import reload_prompt_unless_edited

revision: str = "0154"
down_revision: str | None = "0153"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

PREVIOUS_SEED_HASHES = {
    "exit_criteria_share": (
        "f9b45dc09c4ef361f54b571c72b268a2f48ea761dcd15c3d7cdc5c7522dd4a93"
    ),
}


def upgrade() -> None:
    """Add the stage plans and revision columns; reload Share's criteria."""
    op.create_table(
        "stage_plans",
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
            "journey_id",
            sa.Uuid(),
            sa.ForeignKey("journeys.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "conversation_id",
            sa.Uuid(),
            sa.ForeignKey("conversations.id", ondelete="SET NULL"),
        ),
        sa.Column(
            "message_id",
            sa.Uuid(),
            sa.ForeignKey("conversation_messages.id", ondelete="SET NULL"),
        ),
        sa.Column("step", sa.Text(), nullable=False),
        sa.Column("form", JSONB(), nullable=False),
        sa.Column("made_at", sa.DateTime(timezone=True), nullable=False),
    )
    for column in ("user_id", "journey_id", "conversation_id", "message_id"):
        op.create_index(f"ix_stage_plans_{column}", "stage_plans", [column])
    op.add_column("formulations", sa.Column("revised_at", sa.DateTime(timezone=True)))
    op.add_column(
        "formulations",
        sa.Column("set_aside_revised_at", sa.DateTime(timezone=True)),
    )
    for key, previous_seed_hash in PREVIOUS_SEED_HASHES.items():
        reload_prompt_unless_edited(op.get_bind(), key, previous_seed_hash)


def downgrade() -> None:
    """Drop the revision columns and the stage plans table."""
    op.drop_column("formulations", "set_aside_revised_at")
    op.drop_column("formulations", "revised_at")
    op.drop_table("stage_plans")
