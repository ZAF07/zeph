"""The Act Stage Planner thinks with linked and matched practices.

Knowledge-steering issue 06 (ADR-0047, GRILL D7). On an Act Journey the Act
Stage Planner sees the step's own practices, plus up to 2 matched to the
Journey's quotes and the change goal, each in full, and writes the point it
wants the reply to make; the reply only voices that point. A Direct ask's
reply still gets the practices picked as they are. Its prompt gains the
knowledge rules and the `knowledge_point`, `point_names_idea` and
`knowledge_claims` fields, and is reloaded where no Admin edited it.

Revision ID: 0173
Revises: 0172
Create Date: 2026-12-10
"""

from collections.abc import Sequence

from alembic import op

from companion.adapters.postgres.prompt_reload import reload_prompt_unless_edited

revision: str = "0173"
down_revision: str | None = "0172"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

KEY = "act_stage_planner_prompt"
PREVIOUS_SEED_HASH = "35c98e7a8fda443cb51dbc3ca98514f33c9f301f74683c9efd781cf73ab2dbab"


def upgrade() -> None:
    """Reload the Act Stage Planner's prompt where no Admin edited it."""
    reload_prompt_unless_edited(op.get_bind(), KEY, PREVIOUS_SEED_HASH)


def downgrade() -> None:
    """Nothing to undo: a reloaded prompt stays."""
