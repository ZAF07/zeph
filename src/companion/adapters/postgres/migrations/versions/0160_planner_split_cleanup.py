"""Planner split cleanup: Learning Aims are Casual only, no Journey Curiosities left.

Conversation-director issue 12 (ADR-0044, GRILL Q12). Learning Aims lose
purpose Journey: a held one in a saved Casual Plan is cleared (a Stage
Planner holds its step's aim on the Journey, and its words, written toward a
step or a Formulation, must never be carried into a Casual Plan), and every
saved form drops its Journey Step, Formulation and direct ask fields. The
only Journey Curiosities left are the Reflect and Act invitations: Share
and Explore ones, and any other Curiosity with purpose Journey, are
deleted. The "start Reflect" and "start Act" invitation lines
are no longer read, so their settings are deleted. The Casual Planner's and
Curiosity keeping's prompts are reloaded where no Admin edited them. Four
Understanding Eval cases tested what the Casual Planner no longer does
(saying a told Formulation, a Share Curiosity, an Act practice); they are
removed from the seed, and their stored copies go where no Admin changed
them.

Revision ID: 0160
Revises: 0159
Create Date: 2026-12-09
"""

import logging
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

from companion.adapters.postgres.eval_case_reload import reload_eval_case_unless_edited
from companion.adapters.postgres.prompt_reload import reload_prompt_unless_edited

revision: str = "0160"
down_revision: str | None = "0159"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

logger = logging.getLogger("companion.adapters.postgres.migrations")

PREVIOUS_SEED_HASHES = {
    "casual_planner_prompt": (
        "0ab00fcc398520ee067fabf51ea275bbc25ba057e73f7795fd317597caba1d7f"
    ),
    "curiosity_keeping_prompt": (
        "b51b7e3a72e4c0436fbfa718db064e38ae31aecb03e2859eb288424dbd3d9c01"
    ),
}
RETIRED_SETTINGS = ("invitation_lines_start_reflect", "invitation_lines_start_act")
RETIRED_EVAL_CASES = (
    "told-formulation-said-when-asked-why",
    "untold-formulation-kept-silent",
    "share-curiosity-asked-when-it-fits",
    "practice-offered-only-when-not-when-doesnt-apply",
)


def remove_retired_settings(connection: sa.Connection) -> None:
    """Delete the retired invitation lines, logging what each held first.

    An Admin may have edited them, so their lines go to the backend log
    (ADR-0029) before they are deleted: `grep "retired setting"`.

    Args:
        connection: The migration's database connection (`op.get_bind()`).
    """
    stored = connection.execute(
        sa.text("SELECT key, value FROM platform_settings WHERE key = ANY(:keys)"),
        {"keys": list(RETIRED_SETTINGS)},
    ).all()
    for key, value in stored:
        logger.warning("Deleting the retired setting %s; it held: %s", key, value)
    connection.execute(
        sa.text("DELETE FROM platform_settings WHERE key = ANY(:keys)"),
        {"keys": list(RETIRED_SETTINGS)},
    )


def upgrade() -> None:
    """Clear Journey Learning Aims, delete Journey Curiosities, reload."""
    op.execute(
        "UPDATE casual_plans SET form = jsonb_set(form, '{learning_aim}', 'null') "
        "WHERE form -> 'learning_aim' ->> 'purpose' = 'journey'"
    )
    op.execute(
        "UPDATE casual_plans SET form = jsonb_set(form, '{learning_aim}', "
        "(form -> 'learning_aim') - 'formulation_id' - 'journey_step_id') "
        "WHERE jsonb_typeof(form -> 'learning_aim') = 'object'"
    )
    op.execute(
        "UPDATE casual_plans "
        "SET form = form - 'journey_step' - 'formulations_said' - 'act_ask' "
        "WHERE form ?| array['journey_step', 'formulations_said', 'act_ask']"
    )
    op.execute(
        "DELETE FROM curiosities "
        "WHERE aim IN ('share_formulation', 'explore_formulation') "
        "OR (purpose = 'journey' AND aim <> 'journey_invitation')"
    )
    remove_retired_settings(op.get_bind())
    for key, previous_seed_hash in PREVIOUS_SEED_HASHES.items():
        reload_prompt_unless_edited(op.get_bind(), key, previous_seed_hash)
    for case_key in RETIRED_EVAL_CASES:
        reload_eval_case_unless_edited(op.get_bind(), case_key)


def downgrade() -> None:
    """Nothing to undo: the old aims and Curiosities can't be brought back."""
