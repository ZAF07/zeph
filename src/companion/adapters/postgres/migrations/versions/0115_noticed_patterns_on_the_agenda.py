"""Noticed Patterns get onto the Agenda, and Zeph asks naturally.

`reply_plan_prompt` now says to ask for another story or about a missing
Condition naturally, building on a specific moment the User told, never as
a run of direct questions, and never to say "you tend to…" about a Pattern
not yet shared. It reloads from the seed only where no Admin edited it,
through `reload_prompt_unless_edited`, which logs a warning when it keeps
an edit. Three seeded Understanding Eval Cases now use only clear stories,
so no second Pattern Type is noticed and put on the Agenda beside the one
they test; each reloads only where no Admin edited or archived it. A new
need, `second_situation`, is stored in the existing text column
`exploration_tries.need`, so no column changes. No User data is removed.

Revision ID: 0115
Revises: 0114
Create Date: 2026-12-01
"""

from collections.abc import Sequence

from alembic import op

from companion.adapters.postgres.eval_case_reload import reload_eval_case_unless_edited
from companion.adapters.postgres.prompt_reload import reload_prompt_unless_edited

revision: str = "0115"
down_revision: str | None = "0114"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

PREVIOUS_SEED_HASHES = {
    "reply_plan_prompt": (
        "52997895d279407073075b2d2b3cbcb750e60446ca53996803f2da50c44b6972"
    ),
}
CHANGED_EVAL_CASES = (
    "agenda-not-asked-after-brush-off",
    "agenda-not-asked-after-asked-to-drop",
    "agenda-not-asked-two-conversations-in-a-row",
)


def upgrade() -> None:
    """Reload the Reply Plan prompt and the three Eval Cases where not edited."""
    for key, previous_seed_hash in PREVIOUS_SEED_HASHES.items():
        reload_prompt_unless_edited(op.get_bind(), key, previous_seed_hash)
    for case_key in CHANGED_EVAL_CASES:
        reload_eval_case_unless_edited(op.get_bind(), case_key)


def downgrade() -> None:
    """Keep the prompt and cases as stored: earlier seed texts are not brought back."""
