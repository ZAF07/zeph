"""Zeph holds a Learning Aim across a Conversation.

`reply_plan_prompt` now asks the Reply Plan for a `learning_aim`: what Zeph
is trying to understand about the User, carried across the Conversation's
replies, with how to pick it, when to ask toward it and when to change it
(Zeph more intentional issue 01, ADR-0037). The new seed text is built on the
owner's prod prompt. It reloads only where no Admin edited it (ADR-0029). The
aim is saved in `reply_plans.form` (jsonb), so no table changes.

Revision ID: 0122
Revises: 0121
Create Date: 2026-12-01
"""

from collections.abc import Sequence

from alembic import op

from companion.adapters.postgres.prompt_reload import reload_prompt_unless_edited

revision: str = "0122"
down_revision: str | None = "0121"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

PREVIOUS_SEED_HASHES = {
    "reply_plan_prompt": (
        "a87dd1faaf6446999459ec8e21fdf95402b6a56270a3defa6c6e8b5c9f2cff2f"
    ),
}


def upgrade() -> None:
    """Reload the Reply Plan prompt where no Admin edited it."""
    for key, previous_seed_hash in PREVIOUS_SEED_HASHES.items():
        reload_prompt_unless_edited(op.get_bind(), key, previous_seed_hash)


def downgrade() -> None:
    """Leave the Reply Plan prompt as it is."""
