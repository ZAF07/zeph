"""Check-ins start the Due Journey: a fixed-behaviour Check-in Kind.

Zeph-leads-journeys issue 05 (GRILL Q4). A Check-in Kind with
`starts_due_journey` starts or carries on the User's Due Journey, and each
Check-in records the Journey it was about, so the User's reply starts the
Conversation on it. An existing install gets the new Kind last in its list,
unless a Kind already has its name; a fresh install has no Kinds yet and gets
it from the seed file. A sent Check-in that starts a Journey counts toward
the weekly cap (`starts_journey`) until a reply's Journey ask counts it. The
Director's and the Check-in model's prompts are reloaded where no Admin
edited them.

Revision ID: 0166
Revises: 0165
Create Date: 2026-12-10
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

from companion.adapters.postgres.prompt_reload import reload_prompt_unless_edited

revision: str = "0166"
down_revision: str | None = "0165"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

DUE_JOURNEY_KIND_NAME = "Picking up where we left off"
DUE_JOURNEY_KIND_DESCRIPTION = (
    "A question on something in your life worth a closer look, asked when "
    "the moment is right."
)
PREVIOUS_SEED_HASHES = {
    "conversation_director_prompt": (
        "9203a68c7c5ae26eb0849c8a03c7257d17de74719e6317eb8c9703ffb32b6936"
    ),
    "check_in_prompt": (
        "1e04b5cca98173da8fc48dd12542db3f252abb08f15c2ad50c5bc0658eb7708c"
    ),
}


def upgrade() -> None:
    """Add the Kind flag, the Check-in's Journey and the Kind; reload prompts."""
    op.add_column(
        "check_in_kinds",
        sa.Column(
            "starts_due_journey",
            sa.Boolean,
            nullable=False,
            server_default=sa.false(),
        ),
    )
    op.add_column(
        "check_ins",
        sa.Column(
            "journey_id",
            sa.Uuid,
            sa.ForeignKey("journeys.id", ondelete="SET NULL"),
        ),
    )
    op.add_column(
        "check_ins",
        sa.Column(
            "starts_journey", sa.Boolean, nullable=False, server_default=sa.false()
        ),
    )
    connection = op.get_bind()
    connection.execute(
        sa.text(
            "INSERT INTO check_in_kinds (id, name, description, sort_order, "
            "sends_shared_photo, raises_curiosity, starts_due_journey) "
            "SELECT gen_random_uuid(), :name, :description, "
            "max(sort_order) + 1, false, false, true FROM check_in_kinds "
            "HAVING count(*) > 0 AND NOT bool_or(lower(name) = lower(:name))"
        ).bindparams(
            name=DUE_JOURNEY_KIND_NAME, description=DUE_JOURNEY_KIND_DESCRIPTION
        )
    )
    for key, previous_seed_hash in PREVIOUS_SEED_HASHES.items():
        reload_prompt_unless_edited(connection, key, previous_seed_hash)


def downgrade() -> None:
    """Remove Kinds that start the Due Journey and the columns behind them.

    Past Check-ins of those Kinds keep no Kind, as when an Admin removes one.
    Reloaded prompts stay.
    """
    op.drop_column("check_ins", "starts_journey")
    op.drop_column("check_ins", "journey_id")
    op.execute("DELETE FROM check_in_kinds WHERE starts_due_journey")
    op.drop_column("check_in_kinds", "starts_due_journey")
