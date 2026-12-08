"""Journey evidence keeps its Conversation context (conversation-director issue 04).

Adds `journey_steps.outcome_context`: a copy of the exchange around a step's
outcome (the Zeph message it answered and the messages just before and
after, both sides, word for word, up to the Admin-set "Messages kept around
Journey evidence", 6 to start) and a one-line note on what it shows. It is a
copy, so it outlives Message Retention (as in ADR-0027), and it goes with its
step on Delete My Data and Account Deletion. Outcomes kept before this have
none and are shown as "no context".

Reloads, where no Admin edited them, the Journey judging prompt (it now
writes the note) and the Journey Follow-up prompt (it is now shown the note
and the exchange).

Revision ID: 0150
Revises: 0149
Create Date: 2026-12-08
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

from companion.adapters.postgres.prompt_reload import reload_prompt_unless_edited

revision: str = "0150"
down_revision: str | None = "0149"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

PREVIOUS_SEED_HASHES = {
    "journey_judging_prompt": (
        "32fdbc64366dd770d64b2c56f7fa66d1b5f0d385bdbabcb1e1e3f1f6235f18e3"
    ),
    "journey_follow_up_prompt": (
        "9e89a51a9f9aa7769b8fb1769e100478292b9c998a576a7871dfb0dc7544ef72"
    ),
}


def upgrade() -> None:
    """Add the outcome's context and reload the prompts where unedited."""
    op.add_column(
        "journey_steps",
        sa.Column("outcome_context", JSONB(none_as_null=True), nullable=True),
    )
    for key, previous_seed_hash in PREVIOUS_SEED_HASHES.items():
        reload_prompt_unless_edited(op.get_bind(), key, previous_seed_hash)


def downgrade() -> None:
    """Drop the outcome's context; the prompts stay as they are."""
    op.drop_column("journey_steps", "outcome_context")
