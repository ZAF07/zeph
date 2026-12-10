"""Validate revises when their words go against a part of the possible reason.

Conversation-director issue 17. A real moment the User told that goes against
a named part of the possible reason now counts as Revised at Validate, without
them saying "it doesn't fit". Each Formulation keeps what didn't fit, in the
User's words (`formulations.revised_because`), so the reply right after a
revise names it. Validate's Exit criteria, the Step Check's prompt and the
Understand Stage Planner's prompt are reloaded where no Admin edited them.

Revision ID: 0168
Revises: 0167
Create Date: 2026-12-10
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

from companion.adapters.postgres.prompt_reload import reload_prompt_unless_edited

revision: str = "0168"
down_revision: str | None = "0167"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

PREVIOUS_SEED_HASHES = {
    "exit_criteria_validate": (
        "00dc52b79d5a764dbfd807755b053939afd7d070e652d54e75d2740a9949cf3b"
    ),
    "step_check_prompt": (
        "03953d62726096bbbb90b4c2d48dcffbeb8a29c5a67f327a870319b12f4e4d1c"
    ),
    "understand_stage_planner_prompt": (
        "74be16cfdad47ee12e0eb124408e2657f8bb3964fcef89e4042b08e2ee6a8f74"
    ),
}


def upgrade() -> None:
    """Add what didn't fit to each Formulation and reload the three prompts."""
    op.add_column(
        "formulations",
        sa.Column("revised_because", sa.Text, nullable=False, server_default=""),
    )
    connection = op.get_bind()
    for key, previous_seed_hash in PREVIOUS_SEED_HASHES.items():
        reload_prompt_unless_edited(connection, key, previous_seed_hash)


def downgrade() -> None:
    """Remove what didn't fit from Formulations. Reloaded prompts stay."""
    op.drop_column("formulations", "revised_because")
