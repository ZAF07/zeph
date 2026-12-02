"""The Check-in's answer shape shows `"aim": true`.

A Check-in keeps its link to the unfinished Learning Aim only when the model
answers `"aim": true`. `check_in_prompt` now shows that field in its send
shape and says when to add it (Zeph more intentional issue 07, ADR-0037). It
reloads only where no Admin edited it (ADR-0029).

Revision ID: 0125
Revises: 0124
Create Date: 2026-12-02
"""

from collections.abc import Sequence

from alembic import op

from companion.adapters.postgres.prompt_reload import reload_prompt_unless_edited

revision: str = "0125"
down_revision: str | None = "0124"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

PREVIOUS_SEED_HASHES = {
    "check_in_prompt": (
        "d3d29250f187279c77a4a82d62b9876c0f05af5b17d84af4c3205423fa15b4b8"
    ),
}


def upgrade() -> None:
    """Reload the Check-in prompt where no Admin edited it."""
    for key, previous_seed_hash in PREVIOUS_SEED_HASHES.items():
        reload_prompt_unless_edited(op.get_bind(), key, previous_seed_hash)


def downgrade() -> None:
    """Leave the Check-in prompt as it is."""
