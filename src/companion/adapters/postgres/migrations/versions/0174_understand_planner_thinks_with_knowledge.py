"""The Understand Stage Planner thinks with its item and matched mechanisms.

Knowledge-steering issue 05 (ADR-0047, GRILL D2). The Understand Stage
Planner sees the Formulation's own item, plus up to 2 mechanisms matched to
the Journey's quotes, each in full, and writes the point it wants the reply
to make; the reply only voices that point, and only once the possible reason
may be said. Its prompt gains the knowledge rules and the `knowledge_point`,
`point_names_idea` and `knowledge_claims` fields, and is reloaded where no
Admin edited it.

Revision ID: 0174
Revises: 0173
Create Date: 2026-12-10
"""

from collections.abc import Sequence

from alembic import op

from companion.adapters.postgres.prompt_reload import reload_prompt_unless_edited

revision: str = "0174"
down_revision: str | None = "0173"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

PREVIOUS_SEED_HASHES = {
    "understand_stage_planner_prompt": (
        "5c7637fbb845318d434481851349dbeef1a7286fd85f68ea64b2543e01fd1ef5"
    ),
}


def upgrade() -> None:
    """Reload the Understand Stage Planner's prompt where no Admin edited it."""
    connection = op.get_bind()
    for key, previous_seed_hash in PREVIOUS_SEED_HASHES.items():
        reload_prompt_unless_edited(connection, key, previous_seed_hash)


def downgrade() -> None:
    """Nothing to undo: a reloaded prompt stays."""
