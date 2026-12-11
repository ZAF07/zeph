"""Leads carried over on Curiosities.

Moment-to-journey issue 05 (grill Q1, Q3, Q5, Q8, Q10, Q13). A strong
moment a User shared is a Lead: Zeph goes after one more Occasion of it. A
Lead not found by its chat's end is carried over as a Curiosity with the
new purpose `lead`.

`curiosities` gets one column:

- `moment`: a Lead's moment, as a situation → response guess. Empty for
  every other Curiosity, and for every Curiosity kept before (none is
  backfilled). `purpose` is plain text, so `lead` needs no change there.

Three prompts reload from the seed where no Admin edited them:

- `casual_planner_prompt`: the Lead signs with yes, no and borderline
  examples, the Lead rules, and the `lead`, `moment` and
  `covered_by_pattern` form fields.
- `conversation_director_prompt`: a strong new moment during a Journey's
  stage goes Casual, and a waiting Lead comes before the Due Journey.
- `curiosity_keeping_prompt`: an unlearned Lead aim is worded as a Lead
  Curiosity.

An edited one is kept and a warning is logged; merge the new seed text in
by hand.

Revision ID: 0181
Revises: 0180
Create Date: 2026-12-11
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

from companion.adapters.postgres.prompt_reload import reload_prompt_unless_edited

revision: str = "0181"
down_revision: str | None = "0180"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

PREVIOUS_SEED_HASHES = {
    "casual_planner_prompt": (
        "a5bc03967931f53e1faf3f56e924c62e1eef3d060e33884ed1b6362d849a15fd"
    ),
    "conversation_director_prompt": (
        "8fa73059138a56fa3674ab0f9c38c4478888606571454bc85619c508e216db1c"
    ),
    "curiosity_keeping_prompt": (
        "c2d277ca5b00552a078805de8633fcdcdc35553d6dfc78f056ce0c45d5999aea"
    ),
}


def upgrade() -> None:
    """Add the Lead's moment column and reload the three prompts."""
    op.add_column("curiosities", sa.Column("moment", sa.Text))
    for key, previous_seed_hash in PREVIOUS_SEED_HASHES.items():
        reload_prompt_unless_edited(op.get_bind(), key, previous_seed_hash)


def downgrade() -> None:
    """Drop the moment column; the prompts stay as they are."""
    op.drop_column("curiosities", "moment")
