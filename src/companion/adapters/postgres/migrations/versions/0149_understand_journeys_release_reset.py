"""Understand Journeys, plain names and the Conversation Director release reset.

Adds `formulations.plain_name`: a short name in the User's terms (e.g.
"saying yes to everyone"), written by the Formulation call from now on.
Existing Formulations get one written by code from their hypothesis's
subject: any "They may" opening and the reason after "because", "since", a
comma or a semicolon are cut, and it is kept to 8 words in lower case. No
model is called in a migration.

The release starts fresh (conversation-director issue 02, GRILL Q11a):

- Formulations are kept with their hypothesis, reasoning, Knowledge
  Version, missing evidence, exploration questions and Observation links.
  Hypothesised ones get an Understand Journey at Explore. Exploring and
  Supported and relevant ones go back to Exploring (no longer recognised),
  with an Understand Journey at Validate (Explore and Share reached), so
  they are recognised again under the new bar. Set aside ones stay as they
  are, with no Journey.
- Wiped: Journeys with their steps, asks and invitation Curiosities,
  Journey Follow-ups, Reflections, Change Plans, and the Share and Explore
  Formulation Curiosities.
- Kept: everything else, including the stages a User declined for good
  (`declined_journeys`), so a "no" still means no.

Reloads, where no Admin edited them, the Formulation and Formulation made
at once prompts (they now write the plain name) and the Reply Plan prompt
("Start understanding" is now Explore). The Exit criteria of every step
are new prompts and load from the seed.

The downgrade drops the plain name only: the wiped data can't come back.

Revision ID: 0149
Revises: 0148
Create Date: 2026-12-08
"""

import re
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

from companion.adapters.postgres.prompt_reload import reload_prompt_unless_edited

revision: str = "0149"
down_revision: str | None = "0148"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

PREVIOUS_SEED_HASHES = {
    "formulation_prompt": (
        "cdf82f51006e8cc314054bea32994159d0fa7ed5a811fcccea6e5d01958d03d7"
    ),
    "formulation_at_once_prompt": (
        "e526abe714a6e8b9462461698d9b893e9e55b7683137081ef751eecc638854ee"
    ),
    "reply_plan_prompt": (
        "bc3b87b93169595fa808e54e05aafadc23ff182d436b9147963dcf1e7ba31997"
    ),
}
UNDERSTAND_STEPS = (
    (
        "explore",
        "Enough evidence from their own life, for and against, to share this "
        "possible reason as a plausible idea.",
    ),
    (
        "share",
        "They have heard this possible reason, offered as a possibility, after "
        "saying they want to.",
    ),
    (
        "validate",
        "Whether this possible reason explains their experiences: recognised, "
        "revised or rejected.",
    ),
    (
        "recognise",
        "They understand it, recognise it in their own experiences and can "
        "connect it to specific behaviours, thoughts or emotions, in their own "
        "words.",
    ),
)
SHARED_STEPS = frozenset({"explore", "share"})
MOST_WORDS_IN_PLAIN_NAME = 8
HYPOTHESIS_OPENING = re.compile(
    r"^(they|you|the user)\s+(may|might|could|can|seem to|tend to)\s+", re.IGNORECASE
)
HYPOTHESIS_REASON = re.compile(r"\s*(,|;|\bbecause\b|\bsince\b)\s*")


def plain_name_from(hypothesis: str) -> str:
    """Write a plain name from a hypothesis's subject, with no model.

    Kept here as it was at this migration, so later code changes don't
    change what it does.

    Args:
        hypothesis: The Formulation's hypothesis.

    Returns:
        Its subject in lower case, at most 8 words, with no full stop.
    """
    subject = HYPOTHESIS_REASON.split(hypothesis.strip(), maxsplit=1)[0]
    subject = HYPOTHESIS_OPENING.sub("", subject).strip().rstrip(".")
    return " ".join(subject.split()[:MOST_WORDS_IN_PLAIN_NAME]).lower()


def name_formulations(connection: sa.Connection) -> None:
    """Give each stored Formulation a plain name from its hypothesis.

    Args:
        connection: The migration's database connection.
    """
    rows = connection.execute(sa.text("SELECT id, hypothesis FROM formulations"))
    for row in rows.all():
        connection.execute(
            sa.text("UPDATE formulations SET plain_name = :name WHERE id = :id"),
            {"id": row.id, "name": plain_name_from(row.hypothesis)},
        )


def wipe_journey_data() -> None:
    """Delete Journeys and what hangs off them, and the old Formulation Curiosities."""
    op.execute("DELETE FROM journey_follow_ups")
    op.execute("DELETE FROM reflections")
    op.execute("DELETE FROM change_plans")
    op.execute("DELETE FROM journeys")
    op.execute(
        "DELETE FROM curiosities "
        "WHERE aim IN ('share_formulation', 'explore_formulation')"
    )


def make_understand_journeys(connection: sa.Connection) -> None:
    """Reset shared Formulations to Exploring and give each open one its Journey.

    Args:
        connection: The migration's database connection.
    """
    op.execute(
        "UPDATE formulations SET status = 'exploring', recognised_at = NULL, "
        "updated_at = now() "
        "WHERE status IN ('exploring', 'supported_and_relevant')"
    )
    formulations = connection.execute(
        sa.text(
            "SELECT id, user_id, status FROM formulations "
            "WHERE status IN ('hypothesised', 'exploring')"
        )
    ).all()
    for formulation in formulations:
        journey_id = connection.execute(
            sa.text(
                "INSERT INTO journeys (id, user_id, formulation_id, stage, status, "
                "created_at, updated_at) VALUES (gen_random_uuid(), :user_id, "
                ":formulation_id, 'understand', 'active', now(), now()) "
                "RETURNING id"
            ),
            {"user_id": formulation.user_id, "formulation_id": formulation.id},
        ).scalar_one()
        shared = formulation.status == "exploring"
        for position, (step, goal) in enumerate(UNDERSTAND_STEPS):
            reached = shared and step in SHARED_STEPS
            connection.execute(
                sa.text(
                    "INSERT INTO journey_steps (id, journey_id, position, stage, "
                    "step, status, goal, reached_at, updated_at) VALUES "
                    "(gen_random_uuid(), :journey_id, :position, 'understand', "
                    ":step, :status, :goal, "
                    "CASE WHEN :reached THEN now() END, now())"
                ),
                {
                    "journey_id": journey_id,
                    "position": position,
                    "step": step,
                    "status": "reached" if reached else "pending",
                    "goal": goal,
                    "reached": reached,
                },
            )


def upgrade() -> None:
    """Add plain names, reset Journey data, make Understand Journeys, reload prompts."""
    connection = op.get_bind()
    op.execute(
        "ALTER TABLE formulations ADD COLUMN plain_name text NOT NULL DEFAULT ''"
    )
    name_formulations(connection)
    wipe_journey_data()
    make_understand_journeys(connection)
    for key, previous_seed_hash in PREVIOUS_SEED_HASHES.items():
        reload_prompt_unless_edited(connection, key, previous_seed_hash)


def downgrade() -> None:
    """Drop the plain name; the wiped Journey data can't come back."""
    op.execute("ALTER TABLE formulations DROP COLUMN plain_name")
