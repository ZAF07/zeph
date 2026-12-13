"""An Observe that interprets needs a knowledge item (journey-manager 07, Q15).

The Understand Stage Planner's form says whether its reply gives a reading
of why or what it means (`interprets`), and code holds such a plan to the
knowledge rule, whatever its Move. Observe stays the plain link. The planner
prompt is reloaded where no Admin edited it, and Observe's "how to do it"
is rewritten where it still reads as issue 05 seeded it, so an Admin's own
wording is kept. The texts are written out here, so later seed changes don't
change what this migration does.

Revision ID: 0197
Revises: 0196
Create Date: 2026-12-13
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

from companion.adapters.postgres.prompt_reload import reload_prompt_unless_edited

revision: str = "0197"
down_revision: str | None = "0196"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

PROMPT_KEY = "understand_stage_planner_prompt"
PREVIOUS_SEED_HASH = "afc822c2ef389a1836a717fe4f80f44fb362df8527bdc768d3eadb6dab99cd28"
OBSERVE_HOW_BEFORE = (
    "Say plainly and kindly what you noticed and what it links to, in "
    "their own words (\"that's the second time the effort only went one "
    'way"). No theory and no verdict. Let them make of it what they will.'
)
OBSERVE_HOW_NOW = (
    "Say plainly and kindly what you noticed and what it links to, in their "
    'own words ("you said X before, and now Y"; "that\'s the second time the '
    'effort only went one way"). Only the link: no reading of why, of what it '
    'means or of what they feel underneath ("sounds like", "looks like", '
    '"might be"). A reading explains, so it needs a knowledge item. Let them '
    "make of it what they will."
)


def upgrade() -> None:
    """Reload the planner prompt and Observe's "how to do it", unless edited."""
    connection = op.get_bind()
    reload_prompt_unless_edited(connection, PROMPT_KEY, PREVIOUS_SEED_HASH)
    connection.execute(
        sa.text(
            "UPDATE moves SET how_to_do_it = :now "
            "WHERE name = 'Observe' AND how_to_do_it = :before"
        ),
        {"now": OBSERVE_HOW_NOW, "before": OBSERVE_HOW_BEFORE},
    )


def downgrade() -> None:
    """Leave the reloaded prompt and Observe's wording in place."""
