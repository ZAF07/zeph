"""Every Curiosity has a purpose, a Goal and a target.

Adds to `curiosities` its `purpose` ("life_map" or "journey"), the
`missing_point` a guess fills in its life area, and `journey_step_id`, the
Journey Step a Journey Curiosity moves forward. Journey Steps arrive in a
later migration, which adds that column's foreign key; until then a Journey
Curiosity's target is its Formulation. The life area target is the column
`life_area` added in 0139 (understand-reflect-act issue 04).

Existing Curiosities are left as they are, with no purpose: they still work
until they close. Reloads the Curiosity keeping prompt, which now names
each new Curiosity's purpose and target, and the Reply Plan prompt, whose
Learning Aim now names its purpose, where neither was edited by an Admin.

The downgrade drops the columns and leaves the prompts as they are.

Revision ID: 0141
Revises: 0140
Create Date: 2026-12-06
"""

from collections.abc import Sequence

from alembic import op

from companion.adapters.postgres.prompt_reload import reload_prompt_unless_edited

revision: str = "0141"
down_revision: str | None = "0140"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

PREVIOUS_SEED_HASHES = {
    "curiosity_keeping_prompt": (
        "6ae819295a4cfe95596bee4bf2b7ddf93342f74ef8fbceabbd3103581cb1c72b"
    ),
    "reply_plan_prompt": (
        "d15340c2d96b7aa944a5cbf3f2f164506e29cf58f3fe015be8b6c49abd69bc76"
    ),
}


def upgrade() -> None:
    """Add the purpose, missing point and Journey Step columns; reload prompts."""
    op.execute("ALTER TABLE curiosities ADD COLUMN purpose text")
    op.execute("ALTER TABLE curiosities ADD COLUMN missing_point text")
    op.execute("ALTER TABLE curiosities ADD COLUMN journey_step_id uuid")
    for key, previous_seed_hash in PREVIOUS_SEED_HASHES.items():
        reload_prompt_unless_edited(op.get_bind(), key, previous_seed_hash)


def downgrade() -> None:
    """Drop the columns."""
    op.execute("ALTER TABLE curiosities DROP COLUMN journey_step_id")
    op.execute("ALTER TABLE curiosities DROP COLUMN missing_point")
    op.execute("ALTER TABLE curiosities DROP COLUMN purpose")
