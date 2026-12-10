"""The Understand Stage Planner answers a direct question first.

Conversation-director issue 18. At Validate and Recognise the planner kept
asking for "one real moment" or "one specific friend" after the User had told
real moments, asked "am I wrong?" or said they were confused. Its prompt now
says to answer a direct question first, not to ask for another moment once
some are told (unless it tests a different part), never to ask for a name
again after a pushback, to keep it short and plain when they are confused,
and not to repeat an answered question. Reloaded where no Admin edited it.

Revision ID: 0170
Revises: 0169
Create Date: 2026-12-10
"""

from collections.abc import Sequence

from alembic import op

from companion.adapters.postgres.prompt_reload import reload_prompt_unless_edited

revision: str = "0170"
down_revision: str | None = "0169"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

KEY = "understand_stage_planner_prompt"
PREVIOUS_SEED_HASH = "00b2b0c0e9d40499a9a13303353296c5d06dd2a9e99e6e5712e76c2ce3d7461b"


def upgrade() -> None:
    """Reload the Understand Stage Planner's prompt unless an Admin edited it."""
    reload_prompt_unless_edited(op.get_bind(), KEY, PREVIOUS_SEED_HASH)


def downgrade() -> None:
    """Nothing to undo: a reloaded prompt stays."""
