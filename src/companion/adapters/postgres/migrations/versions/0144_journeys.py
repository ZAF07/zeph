"""Journeys: a Journey per Formulation and stage, its steps, and asks for the cap.

Adds `journeys` (user, Formulation (nullable, for a later Act goal with no
Formulation), stage, status, pause end, "no" count, brush-offs),
`journey_steps` (its fixed steps in order, each with status, goal, agreed
time, reached time and outcome) and `journey_asks` (one row per step raised
per Conversation, with who raised it, for the weekly cap) and
`declined_journeys` (a Formulation and stage the User said a second "no"
to, so that stage is never offered again for it; no content). Deleting a
Formulation deletes its Journeys; deleting a Journey deletes its steps.
`curiosities.journey_step_id` (added in 0141) gets its foreign key: a
Curiosity goes with its step.

Reloads the Reply Plan prompt, which now reads the Journey next steps and
names the one it takes, where no Admin edited it (understand-reflect-act
issue 06). Existing Formulations and Curiosities are left as they are.

Revision ID: 0144
Revises: 0143
Create Date: 2026-12-06
"""

from collections.abc import Sequence

from alembic import op

from companion.adapters.postgres.prompt_reload import reload_prompt_unless_edited

revision: str = "0144"
down_revision: str | None = "0143"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

PREVIOUS_SEED_HASHES = {
    "reply_plan_prompt": (
        "a459213ac6a7d32fe60e7c8103bb598a336901ebb38ee58c7341843177433a0e"
    ),
}


def upgrade() -> None:
    """Add the Journey tables and the Curiosity's step key; reload the prompt."""
    op.execute(
        """
        CREATE TABLE journeys (
            id uuid PRIMARY KEY,
            user_id uuid NOT NULL REFERENCES users (id) ON DELETE CASCADE,
            formulation_id uuid REFERENCES formulations (id) ON DELETE CASCADE,
            stage text NOT NULL,
            status text NOT NULL,
            pause_until timestamptz,
            no_count integer NOT NULL DEFAULT 0,
            brush_offs integer NOT NULL DEFAULT 0,
            created_at timestamptz NOT NULL,
            updated_at timestamptz NOT NULL,
            CONSTRAINT ck_journeys_stage CHECK (stage IN ('reflect', 'act')),
            CONSTRAINT ck_journeys_status
                CHECK (status IN ('active', 'paused', 'ended'))
        )
        """
    )
    op.execute("CREATE INDEX ix_journeys_user_id ON journeys (user_id)")
    op.execute("CREATE INDEX ix_journeys_formulation_id ON journeys (formulation_id)")
    op.execute(
        """
        CREATE TABLE journey_steps (
            id uuid PRIMARY KEY,
            journey_id uuid NOT NULL REFERENCES journeys (id) ON DELETE CASCADE,
            position integer NOT NULL,
            stage text NOT NULL,
            step text NOT NULL,
            status text NOT NULL,
            goal text NOT NULL,
            scheduled_at timestamptz,
            reached_at timestamptz,
            outcome text,
            updated_at timestamptz NOT NULL,
            CONSTRAINT uq_journey_steps_journey_step UNIQUE (journey_id, step),
            CONSTRAINT ck_journey_steps_status
                CHECK (status IN ('pending', 'in_progress', 'reached', 'skipped'))
        )
        """
    )
    op.execute("CREATE INDEX ix_journey_steps_journey_id ON journey_steps (journey_id)")
    op.execute(
        """
        CREATE TABLE journey_asks (
            journey_step_id uuid NOT NULL
                REFERENCES journey_steps (id) ON DELETE CASCADE,
            conversation_id uuid NOT NULL
                REFERENCES conversations (id) ON DELETE CASCADE,
            user_id uuid NOT NULL REFERENCES users (id) ON DELETE CASCADE,
            asked_at timestamptz NOT NULL,
            raised_by text NOT NULL,
            PRIMARY KEY (journey_step_id, conversation_id)
        )
        """
    )
    op.execute(
        "CREATE INDEX ix_journey_asks_user_id_asked_at "
        "ON journey_asks (user_id, asked_at)"
    )
    op.execute(
        """
        CREATE TABLE declined_journeys (
            formulation_id uuid NOT NULL
                REFERENCES formulations (id) ON DELETE CASCADE,
            stage text NOT NULL,
            user_id uuid NOT NULL REFERENCES users (id) ON DELETE CASCADE,
            declined_at timestamptz NOT NULL,
            PRIMARY KEY (formulation_id, stage)
        )
        """
    )
    op.execute(
        "CREATE INDEX ix_declined_journeys_user_id ON declined_journeys (user_id)"
    )
    op.execute("UPDATE curiosities SET journey_step_id = NULL")
    op.execute(
        "ALTER TABLE curiosities ADD CONSTRAINT curiosities_journey_step_id_fkey "
        "FOREIGN KEY (journey_step_id) REFERENCES journey_steps (id) "
        "ON DELETE CASCADE"
    )
    op.execute(
        "CREATE INDEX ix_curiosities_journey_step_id ON curiosities (journey_step_id)"
    )
    for key, previous_seed_hash in PREVIOUS_SEED_HASHES.items():
        reload_prompt_unless_edited(op.get_bind(), key, previous_seed_hash)


def downgrade() -> None:
    """Drop the step key on Curiosities and the Journey tables."""
    op.execute("DROP INDEX ix_curiosities_journey_step_id")
    op.execute(
        "ALTER TABLE curiosities DROP CONSTRAINT curiosities_journey_step_id_fkey"
    )
    op.execute("DROP TABLE declined_journeys")
    op.execute("DROP TABLE journey_asks")
    op.execute("DROP TABLE journey_steps")
    op.execute("DROP TABLE journeys")
