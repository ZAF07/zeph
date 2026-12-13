"""One Formulation per theme and scope.

Journey-manager issue 02 (ADR-0051). A Formulation gets a Scope: a short
text on where in the User's life it applies ("this group of friends, not
Kris"); old ones have none. A Formulation merged into another by the
owner-run merge is Set aside for good and names the one it was merged into.
The Formulation prompt (shown all of the User's open Formulations, may add
to one) and the Formulation made at once prompt (writes a Scope) are
reloaded where no Admin edited them; an edited one is kept and a warning is
logged, to merge by hand.

Revision ID: 0189
Revises: 0188
Create Date: 2026-12-13
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

from companion.adapters.postgres.prompt_reload import reload_prompt_unless_edited

revision: str = "0189"
down_revision: str | None = "0188"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

PREVIOUS_SEED_HASHES = {
    "formulation_prompt": (
        "96644dd5eb455b0f97ca00605f8e437d541f5d1404ac52edffdf79b3891f8989"
    ),
    "formulation_at_once_prompt": (
        "dbff8d96ddcd63dcea27adc399708195282fb4868d86c583e7d491604d2dfc33"
    ),
}


def upgrade() -> None:
    """Add Scope and the merged-into link, and reload the two prompts."""
    op.add_column(
        "formulations",
        sa.Column("scope", sa.Text(), nullable=False, server_default=""),
    )
    op.add_column(
        "formulations",
        sa.Column(
            "merged_into_id",
            sa.Uuid(),
            sa.ForeignKey(
                "formulations.id",
                name="fk_formulations_merged_into_id",
                ondelete="SET NULL",
            ),
            nullable=True,
        ),
    )
    for key, previous_seed_hash in PREVIOUS_SEED_HASHES.items():
        reload_prompt_unless_edited(op.get_bind(), key, previous_seed_hash)


def downgrade() -> None:
    """Drop Scope and the merged-into link; the reloaded prompts stay."""
    op.drop_constraint(
        "fk_formulations_merged_into_id", "formulations", type_="foreignkey"
    )
    op.drop_column("formulations", "merged_into_id")
    op.drop_column("formulations", "scope")
