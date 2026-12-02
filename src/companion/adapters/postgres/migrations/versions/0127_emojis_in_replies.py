"""Zeph uses an emoji when the moment fits and reads the User's emojis.

`response_prompt` now says when a reply may carry an emoji (at most one, never
in heavy moments, copying the User's habits) and `understanding_prompt` reads
the User's emojis and sticker emojis as feeling (emojis issue 01). Both reload
only where no Admin edited them (ADR-0029).

Revision ID: 0127
Revises: 0126
Create Date: 2026-12-02
"""

from collections.abc import Sequence

from alembic import op

from companion.adapters.postgres.prompt_reload import reload_prompt_unless_edited

revision: str = "0127"
down_revision: str | None = "0126"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

PREVIOUS_SEED_HASHES = {
    "response_prompt": (
        "f90b69c0d3c4f725fb0b8d7c2b8cbda97db8d6d395e144499426adeb1f6a4300"
    ),
    "understanding_prompt": (
        "20c8c2f816cd13df78130390817ae6e6e34ad225a944212db9d9a49a1208c685"
    ),
}


def upgrade() -> None:
    """Reload the reply and Understanding prompts where no Admin edited them."""
    for key, previous_seed_hash in PREVIOUS_SEED_HASHES.items():
        reload_prompt_unless_edited(op.get_bind(), key, previous_seed_hash)


def downgrade() -> None:
    """Leave both prompts as they are."""
