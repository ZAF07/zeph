"""Pattern guesses, and tagging stays unswayed.

Curiosities get a Pattern Type ID and a sign ID, for a guess about how the
User acts that fits a Pattern Type of the catalog (ADR-0036). Both are
nullable: Curiosities saved before have none. Nothing is deleted.

The Curiosity keeping prompt explains Pattern guesses and asks for the IDs.
The tagging prompt says a bare "yes" to a leading question is not evidence.
Both reload only where no Admin edited them (ADR-0029).

Revision ID: 0119
Revises: 0118
Create Date: 2026-12-01
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

from companion.adapters.postgres.prompt_reload import reload_prompt_unless_edited

revision: str = "0119"
down_revision: str | None = "0118"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

NEW_COLUMNS = ("pattern_type_id", "sign_id")

PREVIOUS_SEED_HASHES = {
    "curiosity_keeping_prompt": (
        "d2db4027c9e411b4747a227c27f3d54c361442fddd19b535d6d6abc3ab02d4bf"
    ),
    "pattern_tagging_prompt": (
        "58fc47f4c1c2d3dbbb01f0e66666c5650f466683ec937cc39691b5980d06fba9"
    ),
}


def upgrade() -> None:
    """Add the two Curiosity columns and reload the two prompts where unedited."""
    for column in NEW_COLUMNS:
        op.add_column("curiosities", sa.Column(column, sa.Text(), nullable=True))
    for key, previous_seed_hash in PREVIOUS_SEED_HASHES.items():
        reload_prompt_unless_edited(op.get_bind(), key, previous_seed_hash)


def downgrade() -> None:
    """Drop the two Curiosity columns; the prompts are left as they are."""
    for column in NEW_COLUMNS:
        op.drop_column("curiosities", column)
