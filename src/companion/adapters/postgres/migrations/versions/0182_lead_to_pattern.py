"""A Lead's Occasions on Curiosities, and Patterns made from a Lead.

Moment-to-journey issue 06 (grill Q7, Q10, Q13). Once a Lead has
Observations from 2 separate Occasions, code makes the Pattern from it, its
Formulation is checked first, and its Journey starts before those with more
evidence.

Two columns:

- `curiosities.occasion_ids`: the Observations found so far that tell an
  Occasion of a Lead's moment. Empty for every other Curiosity, and for
  every Curiosity kept before (none is backfilled).
- `patterns.from_lead`: whether code made the Pattern from a Lead. False
  for every Pattern kept before.

One prompt reloads from the seed where no Admin edited it:

- `pattern_prompt`: the step is shown the open Leads and says which
  Observations are Occasions of each (the `leads` list in its answer).

An edited one is kept and a warning is logged; merge the new seed text in
by hand.

Revision ID: 0182
Revises: 0181
Create Date: 2026-12-11
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

from companion.adapters.postgres.prompt_reload import reload_prompt_unless_edited

revision: str = "0182"
down_revision: str | None = "0181"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

PREVIOUS_SEED_HASHES = {
    "pattern_prompt": (
        "f7056eeeef03e106852c207c1638655608b66b4259b4d8cefbd3f06fe1af0436"
    ),
}


def upgrade() -> None:
    """Add the two columns and reload the Pattern prompt."""
    op.add_column(
        "curiosities",
        sa.Column(
            "occasion_ids",
            postgresql.ARRAY(sa.Uuid),
            nullable=False,
            server_default="{}",
        ),
    )
    op.add_column(
        "patterns",
        sa.Column("from_lead", sa.Boolean, nullable=False, server_default="false"),
    )
    for key, previous_seed_hash in PREVIOUS_SEED_HASHES.items():
        reload_prompt_unless_edited(op.get_bind(), key, previous_seed_hash)


def downgrade() -> None:
    """Drop the two columns; the prompt stays as it is."""
    op.drop_column("patterns", "from_lead")
    op.drop_column("curiosities", "occasion_ids")
