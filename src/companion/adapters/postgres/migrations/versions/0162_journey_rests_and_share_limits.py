"""Journey rests and no share limits: Zeph never waits for the User.

Zeph-leads-journeys issue 02 (GRILL Q5, Q6, Q10). Two brush-offs now rest a
Journey for a while instead of pausing it until the User raises it, so the
nudge wait is renamed `journey_rest_after_brush_offs_days`, keeping an
Admin's value, and every Journey paused by brush-offs with no end time gets
one: its pause time plus that rest. A first "no" rests a Journey 7 days, not
30: the stored value changes only where it is still 30. The scheduler makes
a Journey whose rest is over active again; a partial index finds them. The
three share limits are deleted, their values logged first. Journey asks get
`starts_journey`: only an ask that started a Journey counts toward the
weekly cap. Journey judging's prompt is reloaded where no Admin edited it:
at Explore only a clear "I don't want to talk about this" is a "no".

Revision ID: 0162
Revises: 0161
Create Date: 2026-12-10
"""

import logging
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

from companion.adapters.postgres.prompt_reload import reload_prompt_unless_edited

revision: str = "0162"
down_revision: str | None = "0161"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

logger = logging.getLogger("companion.adapters.postgres.migrations")

PREVIOUS_SEED_HASHES = {
    "journey_judging_prompt": (
        "341c75c3218bb4daed96fa239044ebe53a0ed31bf2040807490ba8df3d5cd2a2"
    ),
}
OLD_REST_KEY = "journey_nudge_wait_days"
NEW_REST_KEY = "journey_rest_after_brush_offs_days"
DEFAULT_REST_DAYS = 3
PAUSE_AFTER_NO_KEY = "journey_pause_after_no_days"
OLD_PAUSE_AFTER_NO_DAYS = 30
NEW_PAUSE_AFTER_NO_DAYS = 7
RETIRED_SETTINGS = (
    "formulations_exploring_at_once",
    "formulation_share_gap_days",
    "formulation_next_share_days",
)


def remove_retired_settings(connection: sa.Connection) -> None:
    """Delete the three share limits, logging what each held first.

    An Admin may have changed them, so their values go to the backend log
    (ADR-0029) before they are deleted: `grep "retired setting"`.

    Args:
        connection: The migration's database connection (`op.get_bind()`).
    """
    stored = connection.execute(
        sa.text("SELECT key, value FROM platform_settings WHERE key = ANY(:keys)"),
        {"keys": list(RETIRED_SETTINGS)},
    ).all()
    for key, value in stored:
        logger.warning("Deleting the retired setting %s; it held: %s", key, value)
    connection.execute(
        sa.text("DELETE FROM platform_settings WHERE key = ANY(:keys)"),
        {"keys": list(RETIRED_SETTINGS)},
    )


def give_brush_off_pauses_an_end(connection: sa.Connection) -> None:
    """Give each Journey paused by brush-offs with no end time a rest end.

    It ends the stored rest (or 3 days) after it was paused.

    Args:
        connection: The migration's database connection (`op.get_bind()`).
    """
    stored = connection.execute(
        sa.text("SELECT value FROM platform_settings WHERE key = :key"),
        {"key": NEW_REST_KEY},
    ).scalar_one_or_none()
    rest_days = int(stored) if stored is not None else DEFAULT_REST_DAYS
    connection.execute(
        sa.text(
            "UPDATE journeys SET pause_until = COALESCE(paused_at, updated_at) "
            "+ make_interval(days => :days) "
            "WHERE status = 'paused' AND pause_until IS NULL"
        ),
        {"days": rest_days},
    )


def upgrade() -> None:
    """Rename the rest, end brush-off pauses, drop share limits, reload."""
    connection = op.get_bind()
    op.add_column(
        "journey_asks",
        sa.Column(
            "starts_journey",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
    )
    op.create_index(
        "ix_journeys_resting_until",
        "journeys",
        ["pause_until"],
        postgresql_where=sa.text("status = 'paused'"),
    )
    connection.execute(
        sa.text("UPDATE platform_settings SET key = :new WHERE key = :old"),
        {"new": NEW_REST_KEY, "old": OLD_REST_KEY},
    )
    connection.execute(
        sa.text(
            "UPDATE platform_settings SET value = to_jsonb(CAST(:new AS integer)) "
            "WHERE key = :key AND value = to_jsonb(CAST(:old AS integer))"
        ),
        {
            "key": PAUSE_AFTER_NO_KEY,
            "new": NEW_PAUSE_AFTER_NO_DAYS,
            "old": OLD_PAUSE_AFTER_NO_DAYS,
        },
    )
    give_brush_off_pauses_an_end(connection)
    remove_retired_settings(connection)
    for key, previous_seed_hash in PREVIOUS_SEED_HASHES.items():
        reload_prompt_unless_edited(connection, key, previous_seed_hash)


def downgrade() -> None:
    """Rename the rest back and drop `starts_journey` and the index.

    The rest end times, the shorter rest after a "no", the deleted share
    limits and the reloaded prompt are kept.
    """
    op.execute(
        sa.text("UPDATE platform_settings SET key = :old WHERE key = :new").bindparams(
            old=OLD_REST_KEY, new=NEW_REST_KEY
        )
    )
    op.drop_index("ix_journeys_resting_until", table_name="journeys")
    op.drop_column("journey_asks", "starts_journey")
