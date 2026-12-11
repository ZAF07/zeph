"""Conversation-end Journey judging ends Validate, as the Step Check does.

Knowledge-led-replies issue 04 (ADR-0050). The Journey judging prompt is
told about the Understand steps: it judges Share and Validate against their
Admin-written Exit criteria from the whole Conversation, Casual turns
included, ends Validate recognised, revised or rejected, and gives the
Recognition points met with "recognised". The prompt is reloaded where no
Admin edited it; an edited one is kept and a warning is logged, to merge by
hand.

Revision ID: 0188
Revises: 0187
Create Date: 2026-12-11
"""

from collections.abc import Sequence

from alembic import op

from companion.adapters.postgres.prompt_reload import reload_prompt_unless_edited

revision: str = "0188"
down_revision: str | None = "0187"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

KEY = "journey_judging_prompt"
PREVIOUS_SEED_HASH = "73f72330f78632662c5f16e1415c3b3b7c99482946cd1071c357c7c55108dbad"


def upgrade() -> None:
    """Reload the Journey judging prompt where no Admin edited it."""
    reload_prompt_unless_edited(op.get_bind(), KEY, PREVIOUS_SEED_HASH)


def downgrade() -> None:
    """Nothing to undo: the reloaded prompt stays."""
