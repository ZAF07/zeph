"""Zeph asks its saved Curiosities, and they expire.

The Reply Plan prompt no longer counts questions and lists the only reasons
to skip a due Curiosity; the Curiosity keeping prompt asks for an "ask by"
day. Both reload only where no Admin edited them (ADR-0029).

Every waiting Curiosity Curiosity keeping wrote gets an "ask by" day: the
later of the day it was saved and its "not before" day, plus 7 days, or the
deploy day plus 7 days when that is already past. Days are the User's, in
their time zone. Curiosities code writes (Explorations, starters and
Predictions) keep their own. Nothing is deleted.

Revision ID: 0114
Revises: 0113
Create Date: 2026-12-01
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

from companion.adapters.postgres.prompt_reload import reload_prompt_unless_edited

revision: str = "0114"
down_revision: str | None = "0113"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

PREVIOUS_SEED_HASHES = {
    "reply_plan_prompt": (
        "389c421cf8919fc3e31c10fe2775c73d6dc3446aaf8856b7ddca7485fa909b3b"
    ),
    "curiosity_keeping_prompt": (
        "a3f5395e289d5eda6dff3d33f361c47be15f3b088ddd802c0aef2a81d4d1f626"
    ),
}

BACKFILL_ASK_BY = """
WITH ask_by AS (
    SELECT
        curiosity.id,
        GREATEST(
            (curiosity.created_at AT TIME ZONE COALESCE(owner.time_zone, 'UTC'))::date,
            COALESCE(curiosity.not_before, '-infinity'::date)
        ) + 7 AS by_the_rule,
        (now() AT TIME ZONE COALESCE(owner.time_zone, 'UTC'))::date AS deploy_day
    FROM curiosities AS curiosity
    JOIN users AS owner ON owner.id = curiosity.user_id
    WHERE curiosity.state = 'waiting'
      AND curiosity.not_after IS NULL
      AND curiosity.aim NOT IN ('exploration', 'starter', 'prediction')
)
UPDATE curiosities AS curiosity
SET not_after = CASE
    WHEN ask_by.by_the_rule < ask_by.deploy_day THEN ask_by.deploy_day + 7
    ELSE ask_by.by_the_rule
END
FROM ask_by
WHERE curiosity.id = ask_by.id
"""


def upgrade() -> None:
    """Reload the two prompts where unedited and give waiting ones an "ask by" day."""
    for key, previous_seed_hash in PREVIOUS_SEED_HASHES.items():
        reload_prompt_unless_edited(op.get_bind(), key, previous_seed_hash)
    op.execute(sa.text(BACKFILL_ASK_BY))


def downgrade() -> None:
    """Leave the "ask by" days and prompts as they are.

    Which days the backfill set can't be told apart from those the model
    gave, so none is cleared.
    """
