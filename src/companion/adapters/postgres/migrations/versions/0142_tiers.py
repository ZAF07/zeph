"""Tiers: the Tier for everyone and each User's own Tier.

A Tier (Understand, Reflect or Act) says how far Zeph goes with a User
(understand-reflect-act issue 05). It works like a Feature switch: one
Tier for everyone, which starts as Understand and is stored only once an
Admin changes it, and a User's own Tier, stored only while an Admin has set
one. A User's own Tier goes when their account goes.

Revision ID: 0142
Revises: 0141
Create Date: 2026-12-06
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0142"
down_revision: str | None = "0141"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TIERS_CHECK = "tier IN ('understand', 'reflect', 'act')"


def upgrade() -> None:
    """Add the Tier for everyone (one row at most) and the per-User Tiers."""
    op.create_table(
        "everyone_tier",
        sa.Column("id", sa.Boolean, primary_key=True, server_default=sa.true()),
        sa.Column("tier", sa.Text, nullable=False),
        sa.Column(
            "changed_by", sa.Uuid, sa.ForeignKey("users.id", ondelete="SET NULL")
        ),
        sa.Column("changed_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("id", name="everyone_tier_one_row"),
        sa.CheckConstraint(TIERS_CHECK, name="everyone_tier_tier"),
    )
    op.create_table(
        "user_tiers",
        sa.Column(
            "user_id",
            sa.Uuid,
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("tier", sa.Text, nullable=False),
        sa.Column(
            "changed_by", sa.Uuid, sa.ForeignKey("users.id", ondelete="SET NULL")
        ),
        sa.Column("changed_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(TIERS_CHECK, name="user_tiers_tier"),
    )


def downgrade() -> None:
    """Remove the Tiers."""
    op.drop_table("user_tiers")
    op.drop_table("everyone_tier")
