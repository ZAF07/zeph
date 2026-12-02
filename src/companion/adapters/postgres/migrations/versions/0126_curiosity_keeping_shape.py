"""The Conversation-end trace counts what the Learning Aims carried forward.

A Curiosity keeping call keeps how many Curiosities code wrote from Learning
Aims and how many aims it skipped as brushed off, in the Model Call Log and
in Eval traces. Counts only, never words (Zeph more intentional issue 05,
ADR-0037, ADR-0010).

Revision ID: 0126
Revises: 0125
Create Date: 2026-12-02
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0126"
down_revision: str | None = "0125"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Add the Curiosity keeping shape of a model call."""
    for table in ("model_calls", "eval_model_calls"):
        op.add_column(table, sa.Column("curiosity_keeping_shape", postgresql.JSONB()))


def downgrade() -> None:
    """Remove the Curiosity keeping shape of a model call."""
    for table in ("model_calls", "eval_model_calls"):
        op.drop_column(table, "curiosity_keeping_shape")
