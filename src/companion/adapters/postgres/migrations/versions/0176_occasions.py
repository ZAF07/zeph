"""Occasions on Observations, and no limit on open Formulations per User.

Moment-to-journey issue 01 (grill Q2, Q7, Q12). A Pattern needs 2 separate
Occasions, which may be told in one Conversation, instead of a second
Conversation.

`observations` gets four columns:

- `occasion`: the one separate time it happened, in a few words; empty for
  a belief or a vague line.
- `occasion_judged`: whether the Observation step said if it was an
  Occasion. False for every Observation kept before (none is backfilled),
  so each old one counts as one Occasion per Conversation, as before.
- `conversation_id`: the Conversation it came from, filled for old rows
  whose message is still kept. An old row whose message is gone stays
  empty and counts once per day instead.
- `same_occasion_as`: an Observation telling the same moment again, set
  by the Pattern step.

`formulations_open_per_user` is deleted (its stored value is logged
first): only started Journeys are limited now (`journeys_active_at_once`).

`observation_prompt` and `pattern_prompt` reload from the seed where no
Admin edited them. An edited one is kept and a warning is logged; merge
the Occasion rules in by hand.

Revision ID: 0176
Revises: 0175
Create Date: 2026-12-11
"""

import logging
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

from companion.adapters.postgres.prompt_reload import reload_prompt_unless_edited

revision: str = "0176"
down_revision: str | None = "0175"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

logger = logging.getLogger(__name__)

RETIRED_SETTING = "formulations_open_per_user"
PREVIOUS_SEED_HASHES = {
    "observation_prompt": (
        "0b6790b3ef277007793cddb5e0eb6a398a453280a0ea1eb5cded0b6982343ca2"
    ),
    "pattern_prompt": (
        "7ae31963316816ad2747f4c26bd192933782da185080a21424ff4405cd39ec2d"
    ),
}


def upgrade() -> None:
    """Add the Occasion columns, delete the open Formulation cap, reload."""
    connection = op.get_bind()
    op.add_column("observations", sa.Column("occasion", sa.Text))
    op.add_column(
        "observations",
        sa.Column(
            "occasion_judged",
            sa.Boolean,
            nullable=False,
            server_default=sa.false(),
        ),
    )
    op.add_column(
        "observations",
        sa.Column(
            "conversation_id",
            sa.Uuid,
            sa.ForeignKey("conversations.id", ondelete="SET NULL"),
        ),
    )
    op.add_column(
        "observations",
        sa.Column(
            "same_occasion_as",
            sa.Uuid,
            sa.ForeignKey("observations.id", ondelete="SET NULL"),
        ),
    )
    op.create_index(
        "ix_observations_conversation_id", "observations", ["conversation_id"]
    )
    connection.execute(
        sa.text(
            "UPDATE observations o SET conversation_id = m.conversation_id "
            "FROM conversation_messages m WHERE m.id = o.message_id"
        )
    )
    stored = connection.execute(
        sa.text("SELECT value FROM platform_settings WHERE key = :key"),
        {"key": RETIRED_SETTING},
    ).scalar_one_or_none()
    if stored is not None:
        logger.warning(
            "Deleting the retired setting %s; it held: %s", RETIRED_SETTING, stored
        )
    connection.execute(
        sa.text("DELETE FROM platform_settings WHERE key = :key"),
        {"key": RETIRED_SETTING},
    )
    for key, previous_seed_hash in PREVIOUS_SEED_HASHES.items():
        reload_prompt_unless_edited(connection, key, previous_seed_hash)


def downgrade() -> None:
    """Drop the Occasion columns; the cap comes back from the seed on start.

    The reloaded prompts are kept.
    """
    op.drop_index("ix_observations_conversation_id", table_name="observations")
    for column in (
        "same_occasion_as",
        "conversation_id",
        "occasion_judged",
        "occasion",
    ):
        op.drop_column("observations", column)
