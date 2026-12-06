"""Change Plans.

Adds `change_plans`: what a User wants to change and how they are going
about it, made when an Act Journey's "Choose a change" step is reached (one
per Journey): the goal in their words, the practice they chose, the plan,
the Follow-up times, each try and the Review's result. It is User Memory: it
stays when its Journey is deleted (`journey_id` is set to null) and goes
with its User.

Reloads the Journey judging prompt, which now judges the Act steps (the
practice chosen, the plan, each try and the Review by meaning), where no
Admin edited it (understand-reflect-act issue 09).

Revision ID: 0148
Revises: 0147
Create Date: 2026-12-06
"""

from collections.abc import Sequence

from alembic import op

from companion.adapters.postgres.prompt_reload import reload_prompt_unless_edited

revision: str = "0148"
down_revision: str | None = "0147"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

PREVIOUS_SEED_HASHES = {
    "journey_judging_prompt": (
        "e1bb8b6fa9e1c20ead08c6fbe9358c8736e5a779e7327016a4a25e870e8048a3"
    ),
}


def upgrade() -> None:
    """Add Change Plans; reload the prompt."""
    op.execute(
        """
        CREATE TABLE change_plans (
            id uuid PRIMARY KEY,
            user_id uuid NOT NULL REFERENCES users (id) ON DELETE CASCADE,
            journey_id uuid REFERENCES journeys (id) ON DELETE SET NULL,
            goal text NOT NULL,
            practice_version_id uuid
                REFERENCES knowledge_versions (id) ON DELETE SET NULL,
            practice_name text NOT NULL DEFAULT '',
            plan_when text NOT NULL DEFAULT '',
            plan_where text NOT NULL DEFAULT '',
            plan_how_often text NOT NULL DEFAULT '',
            follow_up_times timestamptz[] NOT NULL DEFAULT '{}',
            review_at timestamptz,
            tries jsonb NOT NULL DEFAULT '[]',
            review_result text,
            status text NOT NULL,
            created_at timestamptz NOT NULL,
            updated_at timestamptz NOT NULL,
            CONSTRAINT uq_change_plans_journey_id UNIQUE (journey_id)
        )
        """
    )
    op.execute(
        "CREATE INDEX ix_change_plans_user_id_created_at "
        "ON change_plans (user_id, created_at)"
    )
    for key, previous_seed_hash in PREVIOUS_SEED_HASHES.items():
        reload_prompt_unless_edited(op.get_bind(), key, previous_seed_hash)


def downgrade() -> None:
    """Drop Change Plans."""
    op.execute("DROP TABLE change_plans")
