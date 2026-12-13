"""Journey memory, and Inconclusive (ADR-0051).

Journey-manager issue 03. Zeph remembers what happened on a Journey:
`journey_questions` (queued, asked, answered or held, with the User's
answer and its context), `journey_matching_words` (the User's words about
the Formulation, each marked fits, doesn't fit or unclear) and
`journey_knowledge_offered` (the item, the point said and how it landed).
Each row is deleted with its Journey. `journeys.inconclusive_at` marks an
Understand Journey left Inconclusive, which rests until new supporting
words are kept.

The Journey check and Understand Stage Planner prompts are reloaded where
no Admin edited them.

Revision ID: 0192
Revises: 0191
Create Date: 2026-12-13
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

from companion.adapters.postgres.prompt_reload import reload_prompt_unless_edited

revision: str = "0192"
down_revision: str | None = "0191"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

PREVIOUS_SEED_HASHES = {
    "journey_check_prompt": (
        "67798d0511c37454527eccc700f0021914f9734330916bbbf813996cd3e2a1a3"
    ),
    "understand_stage_planner_prompt": (
        "53baa1bdd475448bb4b2555d1343e9d85f5cc1e32db426a4db5136ffd8edfbf9"
    ),
}
MEMORY_TABLES = (
    "journey_knowledge_offered",
    "journey_matching_words",
    "journey_questions",
)


def owner_columns() -> list[sa.Column[object]]:
    """Write the columns every Journey memory table starts with.

    Returns:
        The ID, the position, the User and the Journey it is deleted with.
    """
    return [
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "position", sa.BigInteger(), sa.Identity(), nullable=False, unique=True
        ),
        sa.Column(
            "user_id",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column(
            "journey_id",
            sa.Uuid(),
            sa.ForeignKey("journeys.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
    ]


def upgrade() -> None:
    """Add the Journey memory tables and the Inconclusive time; reload the prompts."""
    op.add_column("journeys", sa.Column("inconclusive_at", sa.DateTime(timezone=True)))
    op.create_table(
        "journey_questions",
        *owner_columns(),
        sa.Column("question", sa.Text(), nullable=False),
        sa.Column("why", sa.Text(), nullable=False),
        sa.Column("state", sa.Text(), nullable=False),
        sa.Column("status", sa.Text(), nullable=False),
        sa.Column("held_reason", sa.Text(), nullable=False, server_default=""),
        sa.Column("asked_at", sa.DateTime(timezone=True)),
        sa.Column("answer", sa.Text()),
        sa.Column("answer_context", postgresql.JSONB(none_as_null=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "status IN ('queued', 'asked', 'answered', 'held')",
            name="ck_journey_questions_status",
        ),
    )
    op.create_table(
        "journey_matching_words",
        *owner_columns(),
        sa.Column("quote", sa.Text(), nullable=False),
        sa.Column("context", postgresql.JSONB(), nullable=False),
        sa.Column("fit", sa.Text(), nullable=False),
        sa.Column("part", sa.Text(), nullable=False, server_default=""),
        sa.Column("kept_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "fit IN ('fits', 'does_not_fit', 'unclear')",
            name="ck_journey_matching_words_fit",
        ),
    )
    op.create_table(
        "journey_knowledge_offered",
        *owner_columns(),
        sa.Column("knowledge_version_id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("said", sa.Text(), nullable=False),
        sa.Column("landed", sa.Text(), nullable=False),
        sa.Column("offered_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "landed IN ('landed', 'did_not_land', 'no_reaction')",
            name="ck_journey_knowledge_offered_landed",
        ),
    )
    for key, previous_seed_hash in PREVIOUS_SEED_HASHES.items():
        reload_prompt_unless_edited(op.get_bind(), key, previous_seed_hash)


def downgrade() -> None:
    """Drop the Journey memory tables and the Inconclusive time.

    An Inconclusive Journey stays paused with no end time. The reloaded
    prompts stay.
    """
    for table in MEMORY_TABLES:
        op.drop_table(table)
    op.drop_column("journeys", "inconclusive_at")
