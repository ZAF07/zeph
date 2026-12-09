"""The Act Stage Planner, the Direct ask through it, and Change Plan context.

The Act Stage Planner's prompt, model and thinking, and the Act stage's
Moves, are new keys, so they load from the seed file (conversation-director
issue 09, ADR-0044). Its forms on a Journey go in `stage_plans` (0154).

- `directions.direct_ask`: whether a reply's Direction is an Act Tier
  User's Direct ask, which has no Journey.
- `direct_asks`: the Act Stage Planner's form for each Direct ask reply (the
  offer, or their choice) and the next Direction code worked out from the
  choice. It goes with its Conversation.
- `change_plans.goal_context`: a copy of the exchange around the goal and a
  note on what it shows; each try in `tries` holds its own `context`. Goals
  and tries kept before this have none and are shown as "no context".

Reloaded where no Admin edited them: the Step Check's prompt (it now
judges the Act steps), the Conversation Director's (it may pick an Act Tier
User's Direct ask) and the Casual Planner's (its `act_ask` part is gone).

Revision ID: 0158
Revises: 0157
Create Date: 2026-12-09
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

from companion.adapters.postgres.prompt_reload import reload_prompt_unless_edited

revision: str = "0158"
down_revision: str | None = "0157"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

PREVIOUS_SEED_HASHES = {
    "step_check_prompt": (
        "90bb9ee4384d98a5a03917b9e54530ce27403cf1b2ee2817ed3ff147f1c6a00a"
    ),
    "conversation_director_prompt": (
        "8c01630f23a8d2eaa200745658dd92d243813e5fd373671dd0a118e4b271728e"
    ),
    "casual_planner_prompt": (
        "2045141abe4fd8a4c4d0c365553844296ad511c117069eb77925285e05557ef6"
    ),
}


def upgrade() -> None:
    """Add the Direct ask's storage and the Change Plan's context."""
    op.add_column(
        "change_plans",
        sa.Column("goal_context", JSONB(none_as_null=True), nullable=True),
    )
    op.add_column(
        "directions",
        sa.Column("direct_ask", sa.Boolean(), nullable=False, server_default="false"),
    )
    op.create_table(
        "direct_asks",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "position", sa.BigInteger(), sa.Identity(), nullable=False, unique=True
        ),
        sa.Column(
            "user_id",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column(
            "conversation_id",
            sa.Uuid(),
            sa.ForeignKey("conversations.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column(
            "message_id",
            sa.Uuid(),
            sa.ForeignKey("conversation_messages.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("act_ask", JSONB(none_as_null=True), nullable=True),
        sa.Column("step_aim", sa.Text(), nullable=False),
        sa.Column("next_direction", sa.Text(), nullable=True),
        sa.Column(
            "next_journey_id",
            sa.Uuid(),
            sa.ForeignKey("journeys.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("made_at", sa.DateTime(timezone=True), nullable=False),
    )
    for key, previous_seed_hash in PREVIOUS_SEED_HASHES.items():
        reload_prompt_unless_edited(op.get_bind(), key, previous_seed_hash)


def downgrade() -> None:
    """Drop what was added; the prompts stay as they are."""
    op.drop_table("direct_asks")
    op.drop_column("directions", "direct_ask")
    op.drop_column("change_plans", "goal_context")
