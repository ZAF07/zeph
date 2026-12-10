"""Held Journey: being upset mid-Journey holds the Journey, not drops it.

Conversation Director issue 19. Direction records get `held_journey_id`:
the Journey that was under way when code went Casual because the User was
upset, kept until the Director goes back to it. The Director's prompt (the
Held Journey note) and the Casual Planner's prompt (do no Journey work while
they are upset, never ask again what they answered) are reloaded where no
Admin edited them.

Revision ID: 0168
Revises: 0167
Create Date: 2026-12-10
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

from companion.adapters.postgres.prompt_reload import reload_prompt_unless_edited

revision: str = "0168"
down_revision: str | None = "0167"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

PREVIOUS_SEED_HASHES = {
    "conversation_director_prompt": (
        "b55001dd1e5e49c505d18036123496a998d084d3e879b9fb0d968fea43ab5e3a"
    ),
    "casual_planner_prompt": (
        "8c366a22c6fedfd918b9cd3760db758117ebcf73a4f42baa200e598c66b41297"
    ),
}


def upgrade() -> None:
    """Add the Held Journey; reload the Director's and Casual Planner's prompts."""
    op.add_column(
        "directions",
        sa.Column(
            "held_journey_id",
            sa.Uuid(),
            sa.ForeignKey(
                "journeys.id",
                ondelete="SET NULL",
                name="fk_directions_held_journey_id_journeys",
            ),
            nullable=True,
        ),
    )
    op.create_index("ix_directions_held_journey_id", "directions", ["held_journey_id"])
    for key, previous_seed_hash in PREVIOUS_SEED_HASHES.items():
        reload_prompt_unless_edited(op.get_bind(), key, previous_seed_hash)


def downgrade() -> None:
    """Drop the Held Journey; the prompt reloads are kept."""
    op.drop_index("ix_directions_held_journey_id", table_name="directions")
    op.drop_column("directions", "held_journey_id")
