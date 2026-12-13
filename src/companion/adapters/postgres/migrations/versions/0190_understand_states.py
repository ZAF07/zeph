"""Understand steps become states, moved by the Journey check (ADR-0051).

Journey-manager issue 01. Live Understand Journeys keep their place under
the new state names: Explore → Get context, Share → Share, Validate →
Explore it together, Recognise → Aware. The step names are rewritten in
`journey_steps`, in `stage_plans` and in the stored Eval Cases; a step's
goal is rewritten only where it is still the old seed goal (the Act Tier's
Get context keeps its own). The stored Step Check Eval Cases at Share and
Validate are archived, as the Step Check no longer judges Understand.

The Understand Stage Planner prompt and Share's Exit criteria are reloaded
where no Admin edited them. The old Explore, Validate and Recognise Exit
criteria rows stay, unused, so an Admin's text is never dropped.

Revision ID: 0190
Revises: 0189
Create Date: 2026-12-13
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

from companion.adapters.postgres.prompt_reload import reload_prompt_unless_edited

revision: str = "0190"
down_revision: str | None = "0189"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

NEW_NAMES = {
    "explore": "get_context",
    "validate": "explore_together",
    "recognise": "aware",
}
OLD_GOALS = {
    "explore": (
        "Enough evidence from their own life, for and against, to share this "
        "possible reason as a plausible idea."
    ),
    "share": (
        "They have heard this possible reason, offered as a possibility, "
        "after saying they want to."
    ),
    "validate": (
        "Whether this possible reason explains their experiences: recognised, "
        "revised or rejected."
    ),
    "recognise": (
        "They understand it, recognise it in their own experiences and can "
        "connect it to specific behaviours, thoughts or emotions, in their "
        "own words."
    ),
}
NEW_GOALS = {
    "get_context": (
        "Learn their situation and its scope, and already give them "
        "perspectives and ideas from knowledge, without saying the possible "
        "reason."
    ),
    "share": (
        "Ask whether they want to hear Zeph's theory, then say it as a "
        "possibility after their yes."
    ),
    "explore_together": (
        "Help them see it in their own life: explain why, reframe, challenge "
        "and name options that could fit, from knowledge."
    ),
    "aware": "Sum up what they now see about themselves, and offer Reflect.",
}
PREVIOUS_SEED_HASHES = {
    "understand_stage_planner_prompt": (
        "79340a9108c614cc6dd71ef6eb7bf8a4c97cdf6e45693d29c6556c97336dc7b0"
    ),
    "exit_criteria_share": (
        "073448fce3f09d8a8a0c6d00e230e09c14028bc5aa66c98f32bc5cc4ca9ebb97"
    ),
}
UNDERSTAND_STEP_CHECK_CASES = ("share", "explore_together")


def rename_steps(
    connection: sa.Connection, names: dict[str, str], goals: dict[str, tuple[str, str]]
) -> None:
    """Rename Understand steps and their plans, and rewrite seed goals.

    Args:
        connection: The database connection.
        names: Each step name to rewrite, to its new name.
        goals: Each new step name, to the goal to replace and its new goal.
    """
    for old, new in names.items():
        connection.execute(
            sa.text("UPDATE journey_steps SET step = :new WHERE step = :old"),
            {"old": old, "new": new},
        )
        connection.execute(
            sa.text("UPDATE stage_plans SET step = :new WHERE step = :old"),
            {"old": old, "new": new},
        )
        connection.execute(
            sa.text(
                "UPDATE eval_cases SET content = CAST(replace(CAST(content AS text), "
                ":old_step, :new_step) AS jsonb) "
                "WHERE CAST(content AS text) LIKE '%' || :old_step || '%'"
            ),
            {"old_step": f'"step": "{old}"', "new_step": f'"step": "{new}"'},
        )
    for step, (old_goal, new_goal) in goals.items():
        connection.execute(
            sa.text(
                "UPDATE journey_steps SET goal = :new_goal "
                "WHERE step = :step AND goal = :old_goal"
            ),
            {"step": step, "old_goal": old_goal, "new_goal": new_goal},
        )


def upgrade() -> None:
    """Map Understand steps to the new states and reload the prompts."""
    connection = op.get_bind()
    rename_steps(
        connection,
        NEW_NAMES,
        {
            NEW_NAMES.get(old, old): (old_goal, NEW_GOALS[NEW_NAMES.get(old, old)])
            for old, old_goal in OLD_GOALS.items()
        },
    )
    connection.execute(
        sa.text(
            "UPDATE eval_cases SET archived = true "
            "WHERE eval = 'step_check' AND content ->> 'step' = ANY(:steps)"
        ),
        {"steps": list(UNDERSTAND_STEP_CHECK_CASES)},
    )
    for key, previous_seed_hash in PREVIOUS_SEED_HASHES.items():
        reload_prompt_unless_edited(connection, key, previous_seed_hash)


def downgrade() -> None:
    """Map the states back to the old step names.

    The reloaded prompts and the archived Step Check Eval Cases stay.
    """
    connection = op.get_bind()
    rename_steps(
        connection,
        {new: old for old, new in NEW_NAMES.items()},
        {
            old: (NEW_GOALS[NEW_NAMES.get(old, old)], old_goal)
            for old, old_goal in OLD_GOALS.items()
        },
    )
