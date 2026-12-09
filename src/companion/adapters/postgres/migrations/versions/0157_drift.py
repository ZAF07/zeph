"""Drift: the Director says it, code counts it, and Stage Planners pull back.

Direction records get `drifted`: whether the Director said the Message
drifted off the current Journey's stage and code counted it
(conversation-director issue 10). The drift limit is a new key, so it loads
from the seed file. The Director's prompt is reloaded where no Admin edited
it: it now answers "drift", and holds a Direction a sent Follow-up set. The
Understand and Reflect Stage Planners' prompts are reloaded too: they now
pull the User back, firm but warm, when told they drifted.

Revision ID: 0157
Revises: 0156
Create Date: 2026-12-09
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

from companion.adapters.postgres.prompt_reload import reload_prompt_unless_edited

revision: str = "0157"
down_revision: str | None = "0156"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

PREVIOUS_SEED_HASHES = {
    "conversation_director_prompt": (
        "dc605c1ef2250115311b8aac829cb95a0b837d0b9f5a779138ae7f77fdce91d1"
    ),
    "understand_stage_planner_prompt": (
        "8b995ae9eff983d6d44083129d8345e4bcb71beb61ddb18c8b1f888c9fae6c70"
    ),
    "reflect_stage_planner_prompt": (
        "7855c35a40d5bd47a9b8e6b086acf0e085a9841a4fb9bfd028f353e762f6f7ca"
    ),
}


def upgrade() -> None:
    """Add `drifted` to Direction records and reload the three prompts."""
    op.add_column(
        "directions",
        sa.Column("drifted", sa.Boolean(), nullable=False, server_default="false"),
    )
    for key, previous_seed_hash in PREVIOUS_SEED_HASHES.items():
        reload_prompt_unless_edited(op.get_bind(), key, previous_seed_hash)


def downgrade() -> None:
    """Drop `drifted`; the seed reloads are kept."""
    op.drop_column("directions", "drifted")
