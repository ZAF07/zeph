"""The Reflect Stage Planner thinks with linked and matched concepts.

Knowledge-steering issue 04 (ADR-0047, GRILL D3). The Reflect Stage Planner
sees the concepts linked to the Formulation's item, plus up to 2 matched to
the Journey's quotes, each in full, and writes the point it wants the reply
to make; the reply only voices that point. Its prompt gains the knowledge
rules and the `knowledge_point`, `point_names_idea` and `knowledge_claims`
fields, and is reloaded where no Admin edited it.

Revision ID: 0172
Revises: 0171
Create Date: 2026-12-10
"""

from collections.abc import Sequence

from alembic import op

from companion.adapters.postgres.prompt_reload import reload_prompt_unless_edited

revision: str = "0172"
down_revision: str | None = "0171"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

PREVIOUS_SEED_HASHES = {
    "reflect_stage_planner_prompt": (
        "5a4df4a514a22214e013ed0d8bd6e8b50df12d10893d6206507c071feae4d6e3"
    ),
}


def upgrade() -> None:
    """Reload the Reflect Stage Planner's prompt where no Admin edited it."""
    connection = op.get_bind()
    for key, previous_seed_hash in PREVIOUS_SEED_HASHES.items():
        reload_prompt_unless_edited(connection, key, previous_seed_hash)


def downgrade() -> None:
    """Nothing to undo: a reloaded prompt stays."""
