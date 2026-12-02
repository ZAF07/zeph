"""Zeph can put an emoji reaction on the User's text.

`response_prompt` now says when to react to the User's text: often instead
of an emoji in the text, with no text when the reaction says it all, rarely
more than once every few replies, and never with a playful emoji on a
serious or sad text (emojis issue 02). It reloads only where no Admin edited
it (ADR-0029).

Revision ID: 0130
Revises: 0129
Create Date: 2026-12-02
"""

from collections.abc import Sequence

from alembic import op

from companion.adapters.postgres.prompt_reload import reload_prompt_unless_edited

revision: str = "0130"
down_revision: str | None = "0129"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

PREVIOUS_SEED_HASHES = {
    "response_prompt": (
        "6f741bf81273cd2c1593228f17b1b573607a8a7a3570e26488a57d1f990f0d4b"
    ),
}


def upgrade() -> None:
    """Reload the reply prompt where no Admin edited it."""
    for key, previous_seed_hash in PREVIOUS_SEED_HASHES.items():
        reload_prompt_unless_edited(op.get_bind(), key, previous_seed_hash)


def downgrade() -> None:
    """Leave the prompt as it is."""
