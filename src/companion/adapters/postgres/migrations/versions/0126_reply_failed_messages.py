"""The "couldn't reply" text becomes a list Admins can edit.

`reply_failed_message` (one text) becomes `reply_failed_messages` (a list;
one is picked at random each time). Where the stored text is still the
seed text it is removed, so the new seeded list loads. Where it differs, as
after an Admin's edit, it is kept as a one-item list (ADR-0029). Message
pipeline issue 21.

Revision ID: 0126
Revises: 0125
Create Date: 2026-12-02
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

from companion.adapters.postgres.prompt_reload import reload_prompt_unless_edited

revision: str = "0126"
down_revision: str | None = "0125"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

OLD_KEY = "reply_failed_message"
NEW_KEY = "reply_failed_messages"
PREVIOUS_SEED_HASH = "95e8f594ad283d42b56d382824f523c8ebd61515de5eb0f924f910de02f6f7d6"


def upgrade() -> None:
    """Drop the seed text so the list loads, or keep an edited text as a list."""
    connection = op.get_bind()
    reload_prompt_unless_edited(connection, OLD_KEY, PREVIOUS_SEED_HASH)
    connection.execute(
        sa.text(
            "INSERT INTO platform_settings (key, value, updated_at, updated_by) "
            "SELECT :new_key, jsonb_build_array(value), updated_at, updated_by "
            "FROM platform_settings WHERE key = :old_key "
            "ON CONFLICT (key) DO NOTHING"
        ),
        {"new_key": NEW_KEY, "old_key": OLD_KEY},
    )
    connection.execute(
        sa.text("DELETE FROM platform_settings WHERE key = :old_key"),
        {"old_key": OLD_KEY},
    )


def downgrade() -> None:
    """Keep the list's first text as the one text."""
    connection = op.get_bind()
    connection.execute(
        sa.text(
            "INSERT INTO platform_settings (key, value, updated_at, updated_by) "
            "SELECT :old_key, value -> 0, updated_at, updated_by "
            "FROM platform_settings WHERE key = :new_key "
            "ON CONFLICT (key) DO NOTHING"
        ),
        {"new_key": NEW_KEY, "old_key": OLD_KEY},
    )
    connection.execute(
        sa.text("DELETE FROM platform_settings WHERE key = :new_key"),
        {"new_key": NEW_KEY},
    )
