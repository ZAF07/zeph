"""The Journey Manager owns Journeys; Casual stays Casual (ADR-0051).

Journey-manager issue 06. A Direction record keeps whether its reply was on
a Journey's stage until the Stage Planner held the Journey back, so
Conversation-end judging knows the Journey check already read that turn.
Records saved before stay unmarked.

The Director, Casual Planner and Journey judging prompts are reloaded where
no Admin edited them: the Director picks Casual or a Journey and is shown
no step; the Casual Planner does no Journey work; Journey judging judges
an Understand Journey's state only from Casual turns, with the new state
names.

Revision ID: 0193
Revises: 0192
Create Date: 2026-12-13
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

from companion.adapters.postgres.prompt_reload import reload_prompt_unless_edited

revision: str = "0193"
down_revision: str | None = "0192"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

PREVIOUS_SEED_HASHES = {
    "conversation_director_prompt": (
        "0429c15ed3383afcb9e1227cfb6a95e3de42e4681ae30af01d1ae1e3d516a0e8"
    ),
    "casual_planner_prompt": (
        "d2c61832f323a5776700f72020053fe6d2dba5cc9b28618408160b884b92ecda"
    ),
    "journey_judging_prompt": (
        "439ede815047af381194bff4c6769d2252cb5592fc6cf57a2cff5c35ae905854"
    ),
}


def upgrade() -> None:
    """Mark held-back Direction records and reload the prompts."""
    op.add_column(
        "directions",
        sa.Column("held_back", sa.Boolean, nullable=False, server_default=sa.false()),
    )
    connection = op.get_bind()
    for key, previous_seed_hash in PREVIOUS_SEED_HASHES.items():
        reload_prompt_unless_edited(connection, key, previous_seed_hash)


def downgrade() -> None:
    """Remove the held-back mark. The reloaded prompts stay."""
    op.drop_column("directions", "held_back")
