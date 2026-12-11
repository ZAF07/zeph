"""The Understand Stage Planner guides, and asks no two questions in a row.

Knowledge-led-replies issue 01, ADR-0050. Its prompt now aims each reply at
what the User just said (answer first, say what a fitting idea means for
them, no talk of the theory outside Share, only a real open question), shows
what Zeph doesn't know yet as background, guides instead of pinning and asks
whether the reply asks a question. Reloaded where no Admin edited it. Each
model call gains a Stage Plan shape: whether the plan asked a question and
whether the planner was asked again, in the Model Call Log and Eval traces.

Revision ID: 0184
Revises: 0183
Create Date: 2026-12-11
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

from companion.adapters.postgres.prompt_reload import reload_prompt_unless_edited

revision: str = "0184"
down_revision: str | None = "0183"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

KEY = "understand_stage_planner_prompt"
PREVIOUS_SEED_HASH = "58b2c5118b31380ab81f41383ddacc4fe877b34c82ec4999a3f7b42089b59d18"


def upgrade() -> None:
    """Add the Stage Plan shape and reload the prompt unless an Admin edited it."""
    for table in ("model_calls", "eval_model_calls"):
        op.add_column(table, sa.Column("stage_plan_shape", postgresql.JSONB()))
    reload_prompt_unless_edited(op.get_bind(), KEY, PREVIOUS_SEED_HASH)


def downgrade() -> None:
    """Remove the Stage Plan shape; a reloaded prompt stays."""
    for table in ("model_calls", "eval_model_calls"):
        op.drop_column(table, "stage_plan_shape")
