"""Every Curiosity has a goal, and Zeph follows up until it learns it.

Curiosities get a goal, a kind of guess, an outcome after asking and a guess
result (ADR-0036). All four are nullable: Curiosities saved before have
none and work as before. Nothing is deleted.

The Curiosity keeping prompt asks for the goal and kind of guess, judges
the outcome and guess result, and has the new meanings of how the User took
a Curiosity. The Reply Plan prompt says to keep following up, has the same
meanings for `curiosity_taken` and the new `follow_up_curiosity` field. Both
reload only where no Admin edited them (ADR-0029).

Revision ID: 0118
Revises: 0117
Create Date: 2026-12-01
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

from companion.adapters.postgres.prompt_reload import reload_prompt_unless_edited

revision: str = "0118"
down_revision: str | None = "0117"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

NEW_COLUMNS = ("goal", "guess_kind", "outcome", "guess_result")

PREVIOUS_SEED_HASHES = {
    "reply_plan_prompt": (
        "22b220ffbe4cc67bca984fd8486749d3a938df7e7489acd07615bb7583f903f3"
    ),
    "curiosity_keeping_prompt": (
        "3ba0ffd47015378395f86354c9d55f53f7e233234a28d25955903a1ff6142c64"
    ),
}


def upgrade() -> None:
    """Add the four Curiosity columns and reload the two prompts where unedited."""
    for column in NEW_COLUMNS:
        op.add_column("curiosities", sa.Column(column, sa.Text(), nullable=True))
    for key, previous_seed_hash in PREVIOUS_SEED_HASHES.items():
        reload_prompt_unless_edited(op.get_bind(), key, previous_seed_hash)


def downgrade() -> None:
    """Drop the four Curiosity columns; the prompts are left as they are."""
    for column in NEW_COLUMNS:
        op.drop_column("curiosities", column)
