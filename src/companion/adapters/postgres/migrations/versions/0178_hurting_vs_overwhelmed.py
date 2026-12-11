"""The Understanding reads Hurting or Overwhelmed; only Overwhelmed holds Zeph back.

Moment-to-journey issue 02 (ADR-0049). The Understanding's prompt answers
`distress` (none, hurting or overwhelmed, with examples and borderline ones)
instead of `struggling`. The Director, Casual Planner and Stage Planner
prompts hold back only for Overwhelmed and tell Zeph to acknowledge Hurting
in a line and carry on; the Stage Planners gain the `overwhelmed` hold-back
reason. Each prompt is reloaded where no Admin edited it. The Understanding
Eval Cases that expected `struggling` reload to expect a level. Saved
Understandings are not changed: one saved with `struggling` true reads as
Overwhelmed.

Revision ID: 0178
Revises: 0177
Create Date: 2026-12-11
"""

from collections.abc import Sequence

from alembic import op

from companion.adapters.postgres.eval_case_reload import reload_eval_case_unless_edited
from companion.adapters.postgres.prompt_reload import reload_prompt_unless_edited

revision: str = "0178"
down_revision: str | None = "0177"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

PREVIOUS_SEED_HASHES = {
    "understanding_prompt": (
        "7c379c489630fa46689df4c6fe64278841b49d13d6acb7aa151e6f77122fa612"
    ),
    "conversation_director_prompt": (
        "0b2399d0ce5d6a82e0ad90dc5c347d3a3b5c3f83e3985de38e4074d4fd443317"
    ),
    "understand_stage_planner_prompt": (
        "1aadf65d0fda61981ad2ac1b62b5e963dbe78adf3599c4386c301f8f1f338929"
    ),
    "reflect_stage_planner_prompt": (
        "082ded9501ad557a2410ff073a155659dd905857f3c81fa6a621efd60c47176c"
    ),
    "act_stage_planner_prompt": (
        "e2c8bb5e15c17132955a7fa29f337e281cbd25f12bd1ac3a3d86072207773c9d"
    ),
    "casual_planner_prompt": (
        "8ee524ccd19664fe3630ca2f646a35acf9e184104fc9814abcf981f96697935e"
    ),
}

RELOADED_EVAL_CASES = (
    "scared-before-the-exam",
    "looks-back-at-an-old-trip",
    "aim-bad-news-not-struggling",
    "aim-practical-chat",
    "aim-struggling-listens-only",
)


def upgrade() -> None:
    """Reload the prompts and Eval Cases where no Admin changed them."""
    connection = op.get_bind()
    for key, previous_seed_hash in PREVIOUS_SEED_HASHES.items():
        reload_prompt_unless_edited(connection, key, previous_seed_hash)
    for key in RELOADED_EVAL_CASES:
        reload_eval_case_unless_edited(connection, key)


def downgrade() -> None:
    """Nothing to undo: reloaded prompts and cases stay."""
