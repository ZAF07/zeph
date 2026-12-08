"""The Reflect Stage Planner, and the Step Check judging Reflect steps.

The Reflect Stage Planner's prompt, model and thinking, and the Reflect
stage's Moves, are new keys, so they load from the seed file
(conversation-director issue 08, ADR-0044). Its forms go in `stage_plans`,
made in 0154. The Step Check's prompt is reloaded where no Admin edited it:
it now lists the Reflect steps' results, "skipped" for Origins and Links,
and that What I see now's quote is kept as the Reflection.

Revision ID: 0156
Revises: 0155
Create Date: 2026-12-08
"""

from collections.abc import Sequence

from alembic import op

from companion.adapters.postgres.prompt_reload import reload_prompt_unless_edited

revision: str = "0156"
down_revision: str | None = "0155"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

PREVIOUS_SEED_HASHES = {
    "step_check_prompt": (
        "8368eb976f13b8fdb2f73c4f593841eb3a97fb55236f754f448683093c882a50"
    ),
}


def upgrade() -> None:
    """Reload the Step Check's prompt where no Admin edited it."""
    for key, previous_seed_hash in PREVIOUS_SEED_HASHES.items():
        reload_prompt_unless_edited(op.get_bind(), key, previous_seed_hash)


def downgrade() -> None:
    """Nothing to undo: the seed reload is kept."""
