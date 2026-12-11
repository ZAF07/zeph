"""Check-ins opened by a Promised Topic or a Lead, and named-time sends.

Moment-to-journey issue 07 (grill Q5, Q6, Q14).

`curiosities` gets two columns:

- `named_time`: whether the User named a time of day for a Promised Topic
  ("tomorrow morning", "tonight after work"). If no chat came by then,
  Zeph sends it at that time. False for every Curiosity kept before.
- `lead_chat_day`: the day, as the User's clock read, of the chat a Lead
  came from. A Lead may open the Check-in only the day after. Empty for
  every Curiosity kept before, so no old Lead opens a Check-in.

`journey_follow_ups` gets `curiosity_id`: the Promised Topic a named-time
send was for. Deleting the Curiosity keeps the Follow-up.

`check_ins` gets `opener`: what a Check-in's message opened with
("promised_topic" or "lead"), for logs and the prod measures. Empty for
every Check-in sent before.

`curiosity_keeping_prompt` reloads from the seed where no Admin edited it,
so a waiting Promised Topic the User talked through before its time is
closed and not sent at that time. An edited one is kept and a warning is
logged; merge the new line in by hand. The new
`promised_topic_follow_up_prompt` loads from the seed by itself.

Revision ID: 0183
Revises: 0182
Create Date: 2026-12-11
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

from companion.adapters.postgres.prompt_reload import reload_prompt_unless_edited

revision: str = "0183"
down_revision: str | None = "0182"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

PREVIOUS_SEED_HASHES = {
    "curiosity_keeping_prompt": (
        "7165329c3ee9a341cc14c3db4a9baf2e7cfd48791f8409f00f3dc658fec2c5ab"
    ),
}


def upgrade() -> None:
    """Add the four columns and reload the keeping prompt where unedited."""
    for key, previous_seed_hash in PREVIOUS_SEED_HASHES.items():
        reload_prompt_unless_edited(op.get_bind(), key, previous_seed_hash)
    op.add_column(
        "curiosities",
        sa.Column("named_time", sa.Boolean, nullable=False, server_default=sa.false()),
    )
    op.add_column("curiosities", sa.Column("lead_chat_day", sa.Date))
    op.add_column("check_ins", sa.Column("opener", sa.Text))
    op.add_column(
        "journey_follow_ups",
        sa.Column(
            "curiosity_id",
            sa.Uuid,
            sa.ForeignKey("curiosities.id", ondelete="SET NULL"),
            index=True,
        ),
    )


def downgrade() -> None:
    """Drop the four columns; the prompt stays as it is."""
    op.drop_column("check_ins", "opener")
    op.drop_column("journey_follow_ups", "curiosity_id")
    op.drop_column("curiosities", "lead_chat_day")
    op.drop_column("curiosities", "named_time")
