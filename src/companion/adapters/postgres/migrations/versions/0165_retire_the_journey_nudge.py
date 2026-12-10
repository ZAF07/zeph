"""Retire the Journey nudge: Zeph leads through the Due Journey instead.

Zeph-leads-journeys issue 06 (GRILL Q9, ADR-0046). The Casual Planner no
longer asks whether the User wants to start or carry on a Journey, so the
`journey_nudges` table is dropped. Its one setting, the nudge wait, was
already renamed `journey_rest_after_brush_offs_days` by 0162. The Casual
Planner's and the Director's prompts are reloaded where no Admin edited
them: neither mentions a nudge any more.

Revision ID: 0165
Revises: 0164
Create Date: 2026-12-10
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

from companion.adapters.postgres.prompt_reload import reload_prompt_unless_edited

revision: str = "0165"
down_revision: str | None = "0164"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

PREVIOUS_SEED_HASHES = {
    "casual_planner_prompt": (
        "27f8bcd19fd300509da4db2199feda80f8943b12416af0aa2e999b6c83ede398"
    ),
    "conversation_director_prompt": (
        "6efe3f0007010ae02066c0267203a631857f5e6fc14989b70bbe6947ab3a1bb7"
    ),
}


def upgrade() -> None:
    """Drop the Journey nudges table and reload the two prompts."""
    op.drop_table("journey_nudges")
    for key, previous_seed_hash in PREVIOUS_SEED_HASHES.items():
        reload_prompt_unless_edited(op.get_bind(), key, previous_seed_hash)


def downgrade() -> None:
    """Bring back an empty Journey nudges table; the prompts stay."""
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
