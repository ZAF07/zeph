"""What a Learning Aim learns is kept, and never asked again.

`curiosity_keeping_prompt` is now given the Learning Aims Zeph held in the
Conversation, each as it last stood. It words the Curiosity code writes from
an aim from the conversation or a Life Thread left unlearned, and judges a
Curiosity an aim came from knowing what is still missing (Zeph more
intentional issue 04, ADR-0037). It reloads only where no Admin edited it
(ADR-0029). The new Curiosity aim `learning_aim` is text in an existing
column, so no table changes.

Revision ID: 0124
Revises: 0123
Create Date: 2026-12-02
"""

from collections.abc import Sequence

from alembic import op

from companion.adapters.postgres.prompt_reload import reload_prompt_unless_edited

revision: str = "0124"
down_revision: str | None = "0123"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

PREVIOUS_SEED_HASHES = {
    "curiosity_keeping_prompt": (
        "f6f039700074c072f5525df2c9a6e80a8e3a1af0d289b0d713a74367f77a4ca1"
    ),
}


def upgrade() -> None:
    """Reload the Curiosity keeping prompt where no Admin edited it."""
    for key, previous_seed_hash in PREVIOUS_SEED_HASHES.items():
        reload_prompt_unless_edited(op.get_bind(), key, previous_seed_hash)


def downgrade() -> None:
    """Leave the Curiosity keeping prompt as it is."""
