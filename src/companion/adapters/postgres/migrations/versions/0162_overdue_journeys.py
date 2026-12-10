"""Overdue Journeys: code counts the Conversations a Journey was due in.

Zeph-leads-journeys issue 04. Journeys get `due_conversations`: how many
ended Conversations a Journey was the Due Journey in without being started
or carried on; at 2 it is overdue. Direction records get `due_journey_id`:
the Due Journey code marked for that reply, so the count can be kept when
the Conversation ends. The Director's prompt is reloaded where no Admin
edited it: an overdue Due Journey is taken at the first calm message.

Revision ID: 0162
Revises: 0161
Create Date: 2026-12-10
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

from companion.adapters.postgres.prompt_reload import reload_prompt_unless_edited

revision: str = "0162"
down_revision: str | None = "0161"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

PREVIOUS_SEED_HASHES = {
    "conversation_director_prompt": (
        "3efe9ad7ca315f066ec7bcac5afefb41870c3acf4a4311f9ea87d62d0d4ad60b"
    ),
}


def upgrade() -> None:
    """Add the due count and the Due Journey, and reload the Director's prompt."""
    op.add_column(
        "journeys",
        sa.Column(
            "due_conversations", sa.Integer(), nullable=False, server_default="0"
        ),
    )
    op.add_column(
        "directions",
        sa.Column(
            "due_journey_id",
            sa.Uuid(),
            sa.ForeignKey(
                "journeys.id",
                ondelete="SET NULL",
                name="fk_directions_due_journey_id_journeys",
            ),
            nullable=True,
        ),
    )
    op.create_index("ix_directions_due_journey_id", "directions", ["due_journey_id"])
    for key, previous_seed_hash in PREVIOUS_SEED_HASHES.items():
        reload_prompt_unless_edited(op.get_bind(), key, previous_seed_hash)


def downgrade() -> None:
    """Drop the due count and the Due Journey; the prompt reload is kept."""
    op.drop_index("ix_directions_due_journey_id", table_name="directions")
    op.drop_column("directions", "due_journey_id")
    op.drop_column("journeys", "due_conversations")
