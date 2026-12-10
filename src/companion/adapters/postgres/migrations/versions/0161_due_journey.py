"""Due Journey: the Director starts or carries on a Journey at an Opening.

Zeph-leads-journeys issue 01. The Director's prompt now says that a Due
Journey, marked by code, is a reason to change at an Opening (a lull, a topic
winding down, a short reply, a hello, the start of a Conversation), and that
after a natural stop the chat stays Casual. It is reloaded where no Admin
edited it.

Revision ID: 0161
Revises: 0160
Create Date: 2026-12-10
"""

from collections.abc import Sequence

from alembic import op

from companion.adapters.postgres.prompt_reload import reload_prompt_unless_edited

revision: str = "0161"
down_revision: str | None = "0160"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

PREVIOUS_SEED_HASHES = {
    "conversation_director_prompt": (
        "39dae1ddef256b1c89dde5ad9fc415f2f855a9cef045282f13ea469025bdb991"
    ),
}


def upgrade() -> None:
    """Reload the Director's prompt where no Admin edited it."""
    for key, previous_seed_hash in PREVIOUS_SEED_HASHES.items():
        reload_prompt_unless_edited(op.get_bind(), key, previous_seed_hash)


def downgrade() -> None:
    """Leave the prompt as it is: an older seed text is not restored."""
