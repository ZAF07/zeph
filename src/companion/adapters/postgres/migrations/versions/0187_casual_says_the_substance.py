"""The Casual Planner says the substance of an idea, in plain words.

Knowledge-led-replies issue 06 (ADR-0050). The Casual Planner's knowledge
paragraphs no longer keep Knowledge as a silent lens: the reply says what a
fitting idea means for the User's situation, and names it only when they ask.
A practice only explains unless the User's Tier includes Act, which its input
now says. The prompt is reloaded where no Admin edited it; an edited one is
kept and a warning is logged, to merge by hand.

Revision ID: 0187
Revises: 0186
Create Date: 2026-12-11
"""

from collections.abc import Sequence

from alembic import op

from companion.adapters.postgres.prompt_reload import reload_prompt_unless_edited

revision: str = "0187"
down_revision: str | None = "0186"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

PREVIOUS_SEED_HASHES = {
    "casual_planner_prompt": (
        "8b098c561d143b8cb161fe859c06d44479adf8c2142c0912f43a8b6906df43c9"
    ),
}


def upgrade() -> None:
    """Reload the Casual Planner prompt unless an Admin edited it."""
    for key, previous_seed_hash in PREVIOUS_SEED_HASHES.items():
        reload_prompt_unless_edited(op.get_bind(), key, previous_seed_hash)


def downgrade() -> None:
    """Nothing to undo: the reloaded prompt stays."""
