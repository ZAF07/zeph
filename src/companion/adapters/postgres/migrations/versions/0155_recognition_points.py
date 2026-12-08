"""Recognition points and recognition mid-Conversation (issue 07).

Adds `recognition_points`: the three points a User meets before a
Formulation is recognised, each with its quote and a copy of its context
(the shape `journey_steps.outcome_context` keeps). The copy outlives Message
Retention (ADR-0027); a point goes with its Formulation and User, so Delete
My Data and Account Deletion remove it, and keeps going when its
Conversation does.

Adds `formulations.recognition_summed_up_at`, set once Zeph summed a
recognised Formulation up in chat.

Clears `recognised_at` everywhere: until now a bare "yes, that's me" set it,
and only the three points may (ADR-0045). A Formulation Supported and
relevant goes back to Exploring.

Reloads the Step Check and Understand Stage Planner prompts where no Admin
edited them: the Step Check now judges the Recognition points, and the
planner asks toward the ones still missing.

Revision ID: 0155
Revises: 0154
Create Date: 2026-12-08
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

from companion.adapters.postgres.prompt_reload import reload_prompt_unless_edited

revision: str = "0155"
down_revision: str | None = "0154"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

PREVIOUS_SEED_HASHES = {
    "step_check_prompt": (
        "10d461989bdf61386229f23e2b2df19da7fa6e42250efc13058aa179d726666c"
    ),
    "understand_stage_planner_prompt": (
        "8fd3be52cf10dab47f040173c9ee5c84ca895f959710d137b20a8cbb2c971fe5"
    ),
}


def upgrade() -> None:
    """Add Recognition points, clear bare recognitions, reload the prompts."""
    op.create_table(
        "recognition_points",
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
            "formulation_id",
            sa.Uuid(),
            sa.ForeignKey("formulations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "conversation_id",
            sa.Uuid(),
            sa.ForeignKey("conversations.id", ondelete="SET NULL"),
        ),
        sa.Column("point", sa.Text(), nullable=False),
        sa.Column("quote", sa.Text(), nullable=False),
        sa.Column("context", JSONB(), nullable=False),
        sa.Column("met_at", sa.DateTime(timezone=True), nullable=False),
    )
    for column in ("user_id", "formulation_id", "conversation_id"):
        op.create_index(
            f"ix_recognition_points_{column}", "recognition_points", [column]
        )
    op.add_column(
        "formulations",
        sa.Column("recognition_summed_up_at", sa.DateTime(timezone=True)),
    )
    op.execute(
        "UPDATE formulations SET recognised_at = NULL, "
        "status = CASE WHEN status = 'supported_and_relevant' "
        "THEN 'exploring' ELSE status END "
        "WHERE recognised_at IS NOT NULL OR status = 'supported_and_relevant'"
    )
    for key, previous_seed_hash in PREVIOUS_SEED_HASHES.items():
        reload_prompt_unless_edited(op.get_bind(), key, previous_seed_hash)


def downgrade() -> None:
    """Drop the points and the column; recognitions and prompts stay as they are."""
    op.drop_column("formulations", "recognition_summed_up_at")
    op.drop_table("recognition_points")
