"""An Act Tier User asks for help directly: the Understand stage.

Lets a Journey's stage be `understand` (an Act Tier User who chose to look
at why at another time) and adds `journeys.observation_id`, the Observation
an Understand Journey starts from (deleting the Observation deletes the
Journey). Existing Journeys keep none.

Reloads, where no Admin edited them, the Reply Plan prompt, which now fills
`act_ask` when an Act Tier User asks for help, and the Journey Follow-up
prompt, which now also covers an Understand step with no possible reason
yet (understand-reflect-act issue 10).

Revision ID: 0147
Revises: 0146
Create Date: 2026-12-06
"""

from collections.abc import Sequence

from alembic import op

from companion.adapters.postgres.prompt_reload import reload_prompt_unless_edited

revision: str = "0147"
down_revision: str | None = "0146"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

PREVIOUS_SEED_HASHES = {
    "reply_plan_prompt": (
        "4ce54c0ae3978da9b5e9e30744a5d1b975838fe730c7eff0df646b65a81bdd29"
    ),
    "journey_follow_up_prompt": (
        "44c5bcd99ca091c7e7d59697aa0302301ba549664686a4c2d58dad092b0d9c70"
    ),
}


def upgrade() -> None:
    """Allow the Understand stage, add the Observation link; reload two prompts."""
    op.execute("ALTER TABLE journeys DROP CONSTRAINT ck_journeys_stage")
    op.execute(
        "ALTER TABLE journeys ADD CONSTRAINT ck_journeys_stage "
        "CHECK (stage IN ('understand', 'reflect', 'act'))"
    )
    op.execute(
        "ALTER TABLE journeys ADD COLUMN observation_id uuid "
        "REFERENCES observations (id) ON DELETE CASCADE"
    )
    op.execute("CREATE INDEX ix_journeys_observation_id ON journeys (observation_id)")
    for key, previous_seed_hash in PREVIOUS_SEED_HASHES.items():
        reload_prompt_unless_edited(op.get_bind(), key, previous_seed_hash)


def downgrade() -> None:
    """Delete Understand Journeys, drop the Observation link and the stage."""
    op.execute("DELETE FROM journeys WHERE stage = 'understand'")
    op.execute("DROP INDEX ix_journeys_observation_id")
    op.execute("ALTER TABLE journeys DROP COLUMN observation_id")
    op.execute("ALTER TABLE journeys DROP CONSTRAINT ck_journeys_stage")
    op.execute(
        "ALTER TABLE journeys ADD CONSTRAINT ck_journeys_stage "
        "CHECK (stage IN ('reflect', 'act'))"
    )
