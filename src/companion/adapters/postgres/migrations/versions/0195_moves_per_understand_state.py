"""Moves for each Understand state (journey-manager issue 05, ADR-0051).

Adds each Move's "journeys only" setting, off for every Move, so the Casual
Planner never offers a Move made only on Journeys. Adds the Journey Moves
Observe, Synthesise, Explain, Challenge and Conclude last in the order, each
Journey-only, when the platform has Moves but none by that name, ignoring
case: a Move an Admin already made under that name is left as it is. A fresh
install gets them when the seed loads. The Moves each state offers are new
Platform Settings that load from the seed. The Understand Stage Planner
prompt is reloaded where no Admin edited it. The rows are written out here,
so later seed changes don't change what this migration does.

Revision ID: 0195
Revises: 0194
Create Date: 2026-12-13
"""

from collections.abc import Sequence
from uuid import uuid4

import sqlalchemy as sa
from alembic import op

from companion.adapters.postgres.prompt_reload import reload_prompt_unless_edited

revision: str = "0195"
down_revision: str | None = "0194"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

JOURNEY_MOVES = (
    {
        "name": "Observe",
        "explains": False,
        "when_it_fits": (
            "On a Journey, something they just said links to what they told you "
            "before, and saying what you noticed would help them see it. "
            "Repeating their words back is not an Observe."
        ),
        "how_to_do_it": (
            "Say plainly and kindly what you noticed and what it links to, in "
            "their own words (\"that's the second time the effort only went one "
            'way"). No theory and no verdict. Let them make of it what they will.'
        ),
    },
    {
        "name": "Synthesise",
        "explains": False,
        "when_it_fits": (
            "On a Journey, what they have told you adds up to something, and "
            "putting it together would help them see it whole. At Share, it is "
            "how Zeph offers the possible reason."
        ),
        "how_to_do_it": (
            "Pull what they told you into a few plain lines, in their words, and "
            "say what it might add up to, as a possibility, never a fact. When it "
            "is the possible reason, first ask whether they want to hear it, and "
            "say it only after their yes."
        ),
    },
    {
        "name": "Explain",
        "explains": True,
        "when_it_fits": (
            "On a Journey, an idea from the knowledge you were given explains why "
            "people feel or act the way they do, and it fits what they are going "
            "through. Naming options that could fit is an Explain too."
        ),
        "how_to_do_it": (
            "Say openly why people may feel or act this way, from the idea, in "
            "plain everyday words, and what it means for them, in a line or two. "
            "When you name options that could fit, name two or three and push "
            "none: choosing one comes later. Name the idea only if they ask."
        ),
    },
    {
        "name": "Challenge",
        "explains": True,
        "when_it_fits": (
            "On a Journey, after the possible reason was shared, they hold an "
            "assumption that keeps them stuck, and they are steady enough to look "
            "at it from another side."
        ),
        "how_to_do_it": (
            "Question the assumption gently but directly, from the idea: offer "
            "the side they may not have looked at (\"is it that they don't care, "
            "or that they show it differently?\"). Don't argue if they push back; "
            "leave it with them."
        ),
    },
    {
        "name": "Conclude",
        "explains": False,
        "when_it_fits": "On a Journey, they now see it in their own life.",
        "how_to_do_it": (
            "Sum up what they now see, in their own words, in a few short lines. "
            "Add no new idea and no new question."
        ),
    },
)
PROMPT_KEY = "understand_stage_planner_prompt"
PREVIOUS_SEED_HASH = "99ccdac7d03749c0a0a9a8dd7619f18785be7b89c1d574712b589e7eb45af1c8"


def upgrade() -> None:
    """Add "journeys only", the Journey Moves, and reload the planner prompt."""
    op.add_column(
        "moves",
        sa.Column(
            "journeys_only", sa.Boolean, nullable=False, server_default=sa.false()
        ),
    )
    connection = op.get_bind()
    has_moves = connection.execute(
        sa.text("SELECT EXISTS (SELECT 1 FROM moves)")
    ).scalar()
    if has_moves:
        for move in JOURNEY_MOVES:
            add_unless_named(connection, move)
    reload_prompt_unless_edited(connection, PROMPT_KEY, PREVIOUS_SEED_HASH)


def add_unless_named(connection: sa.Connection, move: dict[str, object]) -> None:
    """Add a Journey-only Move last, unless a Move has its name, ignoring case.

    Args:
        connection: The migration's connection.
        move: The Move's name, wording and whether it explains.
    """
    connection.execute(
        sa.text(
            "INSERT INTO moves (id, name, when_it_fits, how_to_do_it, sort_order, "
            "asks_a_question, explains, journeys_only) "
            "SELECT :id, :name, :when_it_fits, :how_to_do_it, max(sort_order) + 1, "
            "false, :explains, true FROM moves "
            "HAVING NOT bool_or(lower(name) = lower(:name))"
        ),
        {**move, "id": uuid4()},
    )


def downgrade() -> None:
    """Remove "journeys only"; leave the Moves and a reloaded prompt in place."""
    op.drop_column("moves", "journeys_only")
