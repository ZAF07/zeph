"""The Safeguard tells relationship trouble from abuse.

The Safeguard prompt says relationship trouble on its own is not abuse, and
that an earlier automatic safety message is not a sign of a crisis
(safeguard issue 02). It reloads only where no Admin edited it (ADR-0029).

Revision ID: 0120
Revises: 0119
Create Date: 2026-12-01
"""

from collections.abc import Sequence

from alembic import op

from companion.adapters.postgres.prompt_reload import reload_prompt_unless_edited

revision: str = "0120"
down_revision: str | None = "0119"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

PREVIOUS_SEED_HASHES = {
    "safeguard_prompt": (
        "0cc7e69d8e1fc70ec7e3db80d663fd02f03a65cfae82eb5b299922d99c5911ce"
    ),
}


def upgrade() -> None:
    """Reload the Safeguard prompt where no Admin edited it."""
    for key, previous_seed_hash in PREVIOUS_SEED_HASHES.items():
        reload_prompt_unless_edited(op.get_bind(), key, previous_seed_hash)


def downgrade() -> None:
    """Leave the Safeguard prompt as it is."""
