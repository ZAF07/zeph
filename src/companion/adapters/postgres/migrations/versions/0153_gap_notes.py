"""Gap notes for the Gap Match (conversation-director issue 06).

Adds `gap_notes`: the User's words that filled a gap in one of their
Journeys during a reply not on that Journey, with the gap, the quote and a
copy of its context (the exchange around it and a one-line note, as
`journey_steps.outcome_context` keeps it). The copy outlives Message
Retention (ADR-0027); a note goes with its User, its Journey and its
Conversation, so Delete My Data and Account Deletion remove it. Each note
names the Direction record of the reply it came after, so the next reply is
shown only the notes kept since the User's last message. The step is kept as
a plain ID, since it is only for reading.

The Gap Match's prompt, model, thinking and closeness bar are new keys, so
they load from the seed file. Reloads, where no Admin edited them, the
Conversation Director prompt (a filled gap is a reason to change) and the
Journey judging prompt (it is shown Gap notes as evidence).

Revision ID: 0153
Revises: 0152
Create Date: 2026-12-08
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

from companion.adapters.postgres.prompt_reload import reload_prompt_unless_edited

revision: str = "0153"
down_revision: str | None = "0152"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

PREVIOUS_SEED_HASHES = {
    "conversation_director_prompt": (
        "e62b205e2707911035532dc8a5de26696761a9c71d35195426da8f280ffcc31e"
    ),
    "journey_judging_prompt": (
        "322c18deaec1801ce94d6c10b2bccacaec91c5b96806f50d01cc65946260b2fa"
    ),
}


def upgrade() -> None:
    """Create the Gap notes table and reload the prompts where unedited."""
    op.create_table(
        "gap_notes",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "position", sa.BigInteger(), sa.Identity(), nullable=False, unique=True
        ),
        sa.Column(
            "user_id",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "journey_id",
            sa.Uuid(),
            sa.ForeignKey("journeys.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("journey_step_id", sa.Uuid()),
        sa.Column(
            "conversation_id",
            sa.Uuid(),
            sa.ForeignKey("conversations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "direction_id",
            sa.Uuid(),
            sa.ForeignKey("directions.id", ondelete="SET NULL"),
        ),
        sa.Column("kind", sa.Text(), nullable=False),
        sa.Column("gap", sa.Text(), nullable=False),
        sa.Column("quote", sa.Text(), nullable=False),
        sa.Column("context", JSONB(), nullable=False),
        sa.Column("made_at", sa.DateTime(timezone=True), nullable=False),
    )
    for column in ("user_id", "journey_id", "conversation_id", "direction_id"):
        op.create_index(f"ix_gap_notes_{column}", "gap_notes", [column])
    for key, previous_seed_hash in PREVIOUS_SEED_HASHES.items():
        reload_prompt_unless_edited(op.get_bind(), key, previous_seed_hash)


def downgrade() -> None:
    """Drop the Gap notes table; the prompts stay as they are."""
    op.drop_table("gap_notes")
