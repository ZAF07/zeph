"""Formulation reactions: when the User last reacted, and their brush-offs.

Adds to `formulations` what code needs to apply the User's reactions to a
Formulation Zeph brought up (intelligence-engine issue 06): `reacted_at`
(when they last reacted in any way, so the next Formulation can be shared
after a reaction), `brush_offs` (how many times in a row they brushed it
off since its newest support) and `brushed_off_at` (when they last did, so
new support lifts the hold).

Revision ID: 0135
Revises: 0134
Create Date: 2026-12-04
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0135"
down_revision: str | None = "0134"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Add the reaction columns to `formulations`."""
    op.execute(
        """
        ALTER TABLE formulations
            ADD COLUMN reacted_at timestamptz,
            ADD COLUMN brush_offs integer NOT NULL DEFAULT 0,
            ADD COLUMN brushed_off_at timestamptz
        """
    )


def downgrade() -> None:
    """Drop the reaction columns from `formulations`."""
    op.execute(
        """
        ALTER TABLE formulations
            DROP COLUMN reacted_at,
            DROP COLUMN brush_offs,
            DROP COLUMN brushed_off_at
        """
    )
