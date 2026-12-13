"""A reply to Zeph's Journey talk stays on its Journey (journey-manager 07, Q16).

The Conversation Director names a reason (`leave_reason`) when it goes
Casual while on a Journey; code keeps the Journey when it names none, so
"What do you mean?" after a Journey reply is answered on the Journey, never
by the Casual Planner. The Director prompt is reloaded where no Admin
edited it.

Revision ID: 0198
Revises: 0197
Create Date: 2026-12-13
"""

from collections.abc import Sequence

from alembic import op

from companion.adapters.postgres.prompt_reload import reload_prompt_unless_edited

revision: str = "0198"
down_revision: str | None = "0197"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

PROMPT_KEY = "conversation_director_prompt"
PREVIOUS_SEED_HASH = "c880830fced877e267de842dc74152001cd97d36c9d317c408bf480e9e2897a0"


def upgrade() -> None:
    """Reload the Director prompt where no Admin edited it."""
    reload_prompt_unless_edited(op.get_bind(), PROMPT_KEY, PREVIOUS_SEED_HASH)


def downgrade() -> None:
    """Leave the reloaded prompt in place."""
