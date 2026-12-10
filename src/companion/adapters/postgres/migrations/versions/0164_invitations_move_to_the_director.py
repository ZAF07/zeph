"""Reflect and Act invitations move to the Director: no invitation Curiosity left.

Zeph-leads-journeys issue 03 (GRILL Q1, Q8). The "start Reflect" and "start
Act" invitations stop being Curiosities the Casual Planner asks: the
Director picks a Reflect or Act Journey not started yet at an Opening, and
its Stage Planner opens with the invitation. Every Journey invitation
Curiosity still waiting or raised is closed, its Journey left as it is: an
unstarted Reflect or Act Journey is due after any Journey carried on. The
Director's, Casual Planner's, Reflect and Act Stage Planners' prompts are
reloaded where no Admin edited them. The "start Reflect" and "start Act"
invitation lines come back from the seed when the app starts.

Revision ID: 0164
Revises: 0163
Create Date: 2026-12-10
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

from companion.adapters.postgres.prompt_reload import reload_prompt_unless_edited

revision: str = "0164"
down_revision: str | None = "0163"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

PREVIOUS_SEED_HASHES = {
    "conversation_director_prompt": (
        "c412045a25acb842b0e7dd9b0570f9eadf53d7100aad41ca9bae9b42eb0a8afd"
    ),
    "casual_planner_prompt": (
        "49974591db48e3cfa2a5448a13c375e2bb3f937078d4b63d5a881235637832d5"
    ),
    "reflect_stage_planner_prompt": (
        "1d1b922b11f7e9481f1c90e1848752865cd7b4cd9e7b7759d45ab584a73a4ff0"
    ),
    "act_stage_planner_prompt": (
        "56d10b651424f6c8b06725cb4d30f2dc3e8662a3169e4eb0014fede8a860908b"
    ),
}


def close_invitation_curiosities(connection: sa.Connection) -> None:
    """Close every Journey invitation Curiosity still waiting or raised.

    Args:
        connection: The migration's database connection (`op.get_bind()`).
    """
    connection.execute(
        sa.text(
            "UPDATE curiosities SET state = 'closed' "
            "WHERE aim = 'journey_invitation' AND state <> 'closed'"
        )
    )


def upgrade() -> None:
    """Close the invitation Curiosities and reload the prompts."""
    connection = op.get_bind()
    close_invitation_curiosities(connection)
    for key, previous_seed_hash in PREVIOUS_SEED_HASHES.items():
        reload_prompt_unless_edited(connection, key, previous_seed_hash)


def downgrade() -> None:
    """Leave everything as it is: closed invitations and prompts stay."""
