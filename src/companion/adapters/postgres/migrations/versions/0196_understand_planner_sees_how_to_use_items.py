"""The Understand Stage Planner sees how to use each item (journey-manager 11).

The planner is now shown each item's explanation, everyday signs, parts,
worked examples and look-alike questions. Its prompt says what each is for:
check their words against the signs, ask a look-alike question when two
ideas could fit, and take the examples as a shape, not words to copy. The
prompt is reloaded where no Admin edited it.

Revision ID: 0196
Revises: 0195
Create Date: 2026-12-13
"""

from collections.abc import Sequence

from alembic import op

from companion.adapters.postgres.prompt_reload import reload_prompt_unless_edited

revision: str = "0196"
down_revision: str | None = "0195"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

PROMPT_KEY = "understand_stage_planner_prompt"
PREVIOUS_SEED_HASH = "bbfbbf66e1d540463a70ae140389991f611d07c19bc7748a5471af67919d7240"


def upgrade() -> None:
    """Reload the Understand Stage Planner prompt where no Admin edited it."""
    reload_prompt_unless_edited(op.get_bind(), PROMPT_KEY, PREVIOUS_SEED_HASH)


def downgrade() -> None:
    """Leave the reloaded prompt in place."""
