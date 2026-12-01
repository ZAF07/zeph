"""Free Agenda places aim at parts of life and unmatched Patterns (ADR-0035).

An Exploration gets a kind (`pattern`, `part_of_life` or `unmatched`) and a
Pattern Area. A part-of-life one has no Pattern, so `pattern_id` and
`pattern_type_id` may be empty; an unmatched one points at the unmatched
Pattern. A User has at most one Exploration per Pattern Area. Every
Exploration kept so far is of a Pattern, so it gets `pattern`. Stopped, a
new state, and the two new needs fit the existing text columns.

`patterns.situation` holds the kind of situation an unmatched Pattern shows
up in, which the Pattern keeping step now writes; it starts empty, and the
next keeping fills it. `pattern_keeping_prompt` reloads from the seed only
where no Admin edited it, through `reload_prompt_unless_edited`, which logs
a warning when it keeps an edit. No User data is removed.

Revision ID: 0117
Revises: 0116
Create Date: 2026-12-01
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

from companion.adapters.postgres.prompt_reload import reload_prompt_unless_edited

revision: str = "0117"
down_revision: str | None = "0116"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

PREVIOUS_SEED_HASHES = {
    "pattern_keeping_prompt": (
        "f718629b432465186d4012a83610f690dcfddf32479d8bb5dfd98da5285963b3"
    ),
}


def upgrade() -> None:
    """Add the kind and Pattern Area of an Exploration, and an unmatched situation."""
    op.add_column(
        "explorations",
        sa.Column("kind", sa.Text, nullable=False, server_default="pattern"),
    )
    op.add_column("explorations", sa.Column("pattern_area", sa.Text))
    op.alter_column("explorations", "pattern_id", nullable=True)
    op.alter_column("explorations", "pattern_type_id", nullable=True)
    op.create_unique_constraint(
        "uq_explorations_user_id_pattern_area",
        "explorations",
        ["user_id", "pattern_area"],
    )
    op.add_column("patterns", sa.Column("situation", sa.Text))
    for key, previous_seed_hash in PREVIOUS_SEED_HASHES.items():
        reload_prompt_unless_edited(op.get_bind(), key, previous_seed_hash)


def downgrade() -> None:
    """Remove part-of-life and unmatched Explorations, then the new columns.

    Their aimed Curiosities and tries go with them. Stopped Explorations of
    a Pattern can't exist, so none are changed.
    """
    op.execute(
        "DELETE FROM curiosities WHERE exploration_id IN "
        "(SELECT id FROM explorations WHERE kind <> 'pattern')"
    )
    op.execute("DELETE FROM explorations WHERE kind <> 'pattern'")
    op.drop_column("patterns", "situation")
    op.drop_constraint(
        "uq_explorations_user_id_pattern_area", "explorations", type_="unique"
    )
    op.alter_column("explorations", "pattern_type_id", nullable=False)
    op.alter_column("explorations", "pattern_id", nullable=False)
    op.drop_column("explorations", "pattern_area")
    op.drop_column("explorations", "kind")
