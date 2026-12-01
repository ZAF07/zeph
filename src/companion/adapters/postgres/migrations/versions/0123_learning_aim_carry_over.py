"""The Learning Aim carries over a break and into Check-ins.

A Check-in may open with the last unfinished Learning Aim. It keeps a link to
the Reply Plan whose aim it carried, and to the Conversation the User replied
in, so that Conversation's first Reply Plan is shown the aim to pick back up
(Zeph more intentional issue 03, ADR-0037). `check_in_prompt` gains one line
saying so; it reloads only where no Admin edited it (ADR-0029).

Revision ID: 0123
Revises: 0122
Create Date: 2026-12-01
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

from companion.adapters.postgres.prompt_reload import reload_prompt_unless_edited

revision: str = "0123"
down_revision: str | None = "0122"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

PREVIOUS_SEED_HASHES = {
    "check_in_prompt": (
        "a9456ab6f6efd5473711e6def5d553bfcb1be2a7441ecd01b2a52d3107b8dd54"
    ),
}


def upgrade() -> None:
    """Add the Check-in's aim and reply links, and reload the Check-in prompt."""
    op.add_column(
        "check_ins",
        sa.Column(
            "learning_aim_reply_plan_id",
            sa.Uuid(),
            sa.ForeignKey("reply_plans.id", ondelete="SET NULL"),
        ),
    )
    op.add_column(
        "check_ins",
        sa.Column(
            "replied_in_conversation_id",
            sa.Uuid(),
            sa.ForeignKey("conversations.id", ondelete="SET NULL"),
        ),
    )
    op.create_index(
        "ix_check_ins_replied_in_conversation_id",
        "check_ins",
        ["replied_in_conversation_id"],
    )
    for key, previous_seed_hash in PREVIOUS_SEED_HASHES.items():
        reload_prompt_unless_edited(op.get_bind(), key, previous_seed_hash)


def downgrade() -> None:
    """Drop the links, leaving the Check-in prompt as it is."""
    op.drop_index("ix_check_ins_replied_in_conversation_id", table_name="check_ins")
    op.drop_column("check_ins", "replied_in_conversation_id")
    op.drop_column("check_ins", "learning_aim_reply_plan_id")
