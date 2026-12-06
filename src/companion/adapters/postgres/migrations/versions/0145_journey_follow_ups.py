"""Journey Follow-ups: sent at the time the User agreed, apart from Check-ins.

Adds `journey_follow_ups` (user, step (set to null when the step goes),
what it covered, the message sent on its own or none when woven into a
reply, when, the Conversation it was woven into or that answers it, and
when the User replied). It is User Memory: Delete My Data removes it with
the Journeys, and deleting the User removes it.

Reloads, where no Admin edited them, the Journey judging prompt, which now
says plainly that "time" covers a step and a moved time, and the Reply Plan
prompt, which now takes a step the User brings up only to put it off or
pick a time, so that time is kept.

Adds two columns to `journey_steps`: `follow_up_held` (its agreed time came
during a Check-in Pause, so the Follow-up is held and Zeph asks for a new
time) and `follow_up_retry_at` (when to try a Follow-up the chat channel
refused again). Existing steps are neither held nor waiting
(understand-reflect-act issue 08).

Revision ID: 0145
Revises: 0144
Create Date: 2026-12-06
"""

from collections.abc import Sequence

from alembic import op

from companion.adapters.postgres.prompt_reload import reload_prompt_unless_edited

revision: str = "0145"
down_revision: str | None = "0144"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

PREVIOUS_SEED_HASHES = {
    "reply_plan_prompt": (
        "631892cbb99d736408a760d64e7885e3e09942f210b9a4500ab7ae3b0c3c2b7c"
    ),
    "journey_judging_prompt": (
        "2a653c92fbe1abe7439039976f6cd983d30001849d1fd5b22bb33a312756a1c6"
    ),
}


def upgrade() -> None:
    """Add the Follow-up table and the two step columns; reload two prompts."""
    op.execute(
        "ALTER TABLE journey_steps "
        "ADD COLUMN follow_up_held boolean NOT NULL DEFAULT false, "
        "ADD COLUMN follow_up_retry_at timestamptz"
    )
    op.execute(
        """
        CREATE TABLE journey_follow_ups (
            id uuid PRIMARY KEY,
            user_id uuid NOT NULL REFERENCES users (id) ON DELETE CASCADE,
            journey_step_id uuid REFERENCES journey_steps (id) ON DELETE SET NULL,
            covered text NOT NULL,
            decided_at timestamptz NOT NULL,
            message text,
            woven_in boolean NOT NULL DEFAULT false,
            conversation_id uuid REFERENCES conversations (id) ON DELETE SET NULL,
            replied_at timestamptz
        )
        """
    )
    op.execute(
        "CREATE INDEX ix_journey_follow_ups_user_id_decided_at "
        "ON journey_follow_ups (user_id, decided_at)"
    )
    op.execute(
        "CREATE INDEX ix_journey_follow_ups_journey_step_id "
        "ON journey_follow_ups (journey_step_id)"
    )
    op.execute(
        "CREATE INDEX ix_journey_steps_scheduled_at ON journey_steps (scheduled_at) "
        "WHERE scheduled_at IS NOT NULL"
    )
    for key, previous_seed_hash in PREVIOUS_SEED_HASHES.items():
        reload_prompt_unless_edited(op.get_bind(), key, previous_seed_hash)


def downgrade() -> None:
    """Drop the Follow-up table and the two step columns."""
    op.execute("DROP INDEX ix_journey_steps_scheduled_at")
    op.execute("DROP TABLE journey_follow_ups")
    op.execute(
        "ALTER TABLE journey_steps DROP COLUMN follow_up_retry_at, "
        "DROP COLUMN follow_up_held"
    )
