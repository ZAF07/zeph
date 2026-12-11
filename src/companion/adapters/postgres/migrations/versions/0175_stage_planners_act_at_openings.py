"""Zeph acts on a Due Journey at every Opening, or holds back for a valid reason.

Conversation-director issue 22. The Director's prompt gains prod Opening
examples ("For sure man", a complete answer to Zeph's question) and, when a
Due Journey is listed and it's unclear, calls it an Opening instead of
picking Casual. Each Stage Planner's prompt (Understand, Reflect, Act) is
told the Director's reason, gains `not_now_reason` with its fixed list
(asked_to_stop, urgent_new_topic) and the reasons that are never valid, and
reads its earlier plans as what was done, not a rule. Reloaded where no Admin
edited them.

Revision ID: 0175
Revises: 0174
Create Date: 2026-12-11
"""

from collections.abc import Sequence

from alembic import op

from companion.adapters.postgres.prompt_reload import reload_prompt_unless_edited

revision: str = "0175"
down_revision: str | None = "0174"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

PREVIOUS_SEED_HASHES = {
    "conversation_director_prompt": (
        "6141eb971f7370e909ca2a2f5316c49e5cf92d482afcf5149998e4845355cc40"
    ),
    "understand_stage_planner_prompt": (
        "08141bedbd57ce651150957099658a6d323d1849ea0c5ccc041db1e42bdbe6b9"
    ),
    "reflect_stage_planner_prompt": (
        "0d08daa00b4a3f5f87257d1efdabd69a6db0e4cffcffe35ff0bc3f8ae2f67db0"
    ),
    "act_stage_planner_prompt": (
        "8c505a16fc7740c930723009ad10b47ad76dccec264fbc3a00358b3ea3fb5559"
    ),
}


def upgrade() -> None:
    """Reload the Director's and Stage Planners' prompts where no Admin edited them."""
    connection = op.get_bind()
    for key, previous_seed_hash in PREVIOUS_SEED_HASHES.items():
        reload_prompt_unless_edited(connection, key, previous_seed_hash)


def downgrade() -> None:
    """Nothing to undo: a reloaded prompt stays."""
