"""The Memories page's line under its heading names the Life Map.

The Memories page now opens on the Life map tab and no longer has "What
helps you" (understand-reflect-act issue 03), so the seed text of the line
under its heading changed. This removes the stored `memories.hero.lead`
Copy slot only where it still holds one of the earlier seed texts, so the
new seed text loads; a text an Admin wrote stays. The new and removed
Memories slots need nothing here: they are added and removed when the seed
loads.

The downgrade does nothing: the earlier text does not come back.

Revision ID: 0140
Revises: 0139
Create Date: 2026-12-06
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0140"
down_revision: str | None = "0139"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

PREVIOUS_COPY_TEXTS = {
    "memories.hero.lead": (
        (
            "What Zeph remembers, what it knows about you, what's going on in "
            "your life, what helps you, the patterns it has noticed, a short "
            "account of each day you talked and the photos it kept. Delete "
            "anything you'd rather it forgot."
        ),
        (
            "What Zeph remembers, what it knows about you, what's going on in "
            "your life, what helps you, the patterns it has noticed, short "
            "summaries of past Conversations and the photos it kept. Delete "
            "anything you'd rather it forgot."
        ),
        (
            "What Zeph remembers, what it knows about you, what's going on in "
            "your life, what helps you, short summaries of past Conversations "
            "and the photos it kept. Delete anything you'd rather it forgot."
        ),
    ),
}


def upgrade() -> None:
    """Remove the stored line where it still holds an earlier seed text."""
    connection = op.get_bind()
    for key, previous_texts in PREVIOUS_COPY_TEXTS.items():
        for previous_text in previous_texts:
            connection.execute(
                sa.text("DELETE FROM copy_slots WHERE key = :key AND text = :text"),
                {"key": key, "text": previous_text},
            )


def downgrade() -> None:
    """Do nothing: the earlier text does not come back."""
