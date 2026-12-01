"""Agenda Eval cases judge the result, not the route.

Where Zeph should ask, the seeded Understanding Agenda cases no longer check
that the Reply Plan brought up the aimed Curiosity; a Judge rule checks what
the reply turns toward instead. `no_you_tend_to` now fails only on a claim
about the User, not on a question. A rule's text is copied into each case
that names it, so every changed case reloads, each only where no Admin
edited or archived it (a warning names any kept). No User data is touched.

Revision ID: 0116
Revises: 0115
Create Date: 2026-12-01
"""

from collections.abc import Sequence

from alembic import op

from companion.adapters.postgres.eval_case_reload import reload_eval_case_unless_edited

revision: str = "0116"
down_revision: str | None = "0115"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

CHANGED_EVAL_CASES = (
    "agenda-unclear-story-asked",
    "agenda-counter-test-asked",
    "agenda-thought-experiment-asked",
    "agenda-two-explorations-top-one-asked",
    "agenda-condition-one-sided-asked",
    "agenda-state-gap-asked-openly",
    "agenda-noticed-second-situation-asked",
    "agenda-condition-asked-naturally",
    "agenda-no-you-tend-to-before-sharing",
)


def upgrade() -> None:
    """Reload the changed Agenda cases where no Admin changed them."""
    for case_key in CHANGED_EVAL_CASES:
        reload_eval_case_unless_edited(op.get_bind(), case_key)


def downgrade() -> None:
    """Keep the cases as stored: the earlier seed cases are not brought back."""
