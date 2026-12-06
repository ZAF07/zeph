"""Reflections, and the fact-check ID on knowledge claims.

Adds `reflections`: what a User said they now see, in their own words, kept
when a Reflect Journey's "What I see now" step is reached (one per Journey).
It is User Memory: it stays when its Journey is deleted (`journey_id` is set
to null) and goes with its User.

Adds `knowledge_claims.fact_check_id`, the fact-check ledger entry a claim
rests on (e.g. "FC-004"), so the Origins step can show the claim behind the
route it offers. Claims loaded before keep "".

Reloads the Journey judging prompt, which now judges an avoided Origins step
and when "What I see now" is reached, where no Admin edited it
(understand-reflect-act issue 07).

Revision ID: 0146
Revises: 0145
Create Date: 2026-12-06
"""

from collections.abc import Sequence

from alembic import op

from companion.adapters.postgres.prompt_reload import reload_prompt_unless_edited

revision: str = "0146"
down_revision: str | None = "0145"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

PREVIOUS_SEED_HASHES = {
    "journey_judging_prompt": (
        "d65e1b9533a1deacc4a888b94bbbcfb7eea588b5b27fbacbcae0b4f0ac753573"
    ),
}


def upgrade() -> None:
    """Add Reflections and the claim's fact-check ID; reload the prompt."""
    op.execute(
        """
        CREATE TABLE reflections (
            id uuid PRIMARY KEY,
            user_id uuid NOT NULL REFERENCES users (id) ON DELETE CASCADE,
            journey_id uuid REFERENCES journeys (id) ON DELETE SET NULL,
            text text NOT NULL,
            created_at timestamptz NOT NULL,
            CONSTRAINT uq_reflections_journey_id UNIQUE (journey_id)
        )
        """
    )
    op.execute(
        "CREATE INDEX ix_reflections_user_id_created_at "
        "ON reflections (user_id, created_at)"
    )
    op.execute(
        "ALTER TABLE knowledge_claims ADD COLUMN fact_check_id text NOT NULL DEFAULT ''"
    )
    for key, previous_seed_hash in PREVIOUS_SEED_HASHES.items():
        reload_prompt_unless_edited(op.get_bind(), key, previous_seed_hash)


def downgrade() -> None:
    """Drop the claim's fact-check ID and Reflections."""
    op.execute("ALTER TABLE knowledge_claims DROP COLUMN fact_check_id")
    op.execute("DROP TABLE reflections")
