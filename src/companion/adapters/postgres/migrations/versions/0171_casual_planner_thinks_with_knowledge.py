"""The Casual Planner thinks with the full knowledge item and writes a point.

Knowledge-steering issue 01 (ADR-0047). The Casual Planner now sees each
knowledge candidate in full and writes the point it wants the reply to make;
the reply only voices that point. Its prompt's knowledge section is rewritten
(a silent lens by default) and reloaded where no Admin edited it.

Revision ID: 0171
Revises: 0170
Create Date: 2026-12-10
"""

from collections.abc import Sequence

from alembic import op

from companion.adapters.postgres.prompt_reload import reload_prompt_unless_edited

revision: str = "0171"
down_revision: str | None = "0170"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

PREVIOUS_SEED_HASHES = {
    "casual_planner_prompt": (
        "fdc9f475ab0e4d376b286ee5dc869cec6acba42f4792239d55211b82d7385f75"
    ),
}


def upgrade() -> None:
    """Reload the Casual Planner's prompt where no Admin edited it."""
    connection = op.get_bind()
    for key, previous_seed_hash in PREVIOUS_SEED_HASHES.items():
        reload_prompt_unless_edited(connection, key, previous_seed_hash)


def downgrade() -> None:
    """Nothing to undo: a reloaded prompt stays."""
