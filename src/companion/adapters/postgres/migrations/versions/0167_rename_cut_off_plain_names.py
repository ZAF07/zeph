"""Rename Formulation plain names that kept a hypothesis's framing opening.

Conversation-director issue 16. Migration 0149 named each stored Formulation
from its hypothesis, and a hypothesis opening "One way to see it:" or
"Another possibility:" kept that opening as its name. This renames only those
Formulations whose name is still exactly what 0149 wrote, so a name the model
gave later is kept. The downgrade leaves names as they are.

Revision ID: 0167
Revises: 0166
Create Date: 2026-12-10
"""

import re
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0167"
down_revision: str | None = "0166"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

MOST_WORDS_IN_PLAIN_NAME = 8
OPENING_0149 = re.compile(
    r"^(they|you|the user)\s+(may|might|could|can|seem to|tend to)\s+", re.IGNORECASE
)
OPENING = re.compile(
    r"^(they|you|the user|she|he)\s+(may|might|could|can|seem to|tend to)\s+",
    re.IGNORECASE,
)
FRAMING = re.compile(
    r"^(one way to see it|another possibility|another way to see it|"
    r"it (may|might|could) be)(\s+is)?(\s+that)?\s*:?\s*",
    re.IGNORECASE,
)
LEADING_REASON = re.compile(r"^(because|since)\b[^,;]*[,;]\s*", re.IGNORECASE)
REASON = re.compile(r"\s*(,|;|\bbecause\b|\bsince\b)\s*")


def name_0149_gave(hypothesis: str) -> str:
    """The plain name migration 0149 wrote for a hypothesis.

    Args:
        hypothesis: The Formulation's hypothesis.

    Returns:
        The name as 0149 wrote it.
    """
    subject = REASON.split(hypothesis.strip(), maxsplit=1)[0]
    subject = OPENING_0149.sub("", subject).strip().rstrip(".")
    return " ".join(subject.split()[:MOST_WORDS_IN_PLAIN_NAME]).lower()


def plain_name_from(hypothesis: str) -> str:
    """Write a plain name from a hypothesis, leaving out its framing.

    Kept here as it was at this migration, so later code changes don't
    change what it does.

    Args:
        hypothesis: The Formulation's hypothesis.

    Returns:
        Its subject in lower case, at most 8 words, with no full stop.
    """
    unframed = FRAMING.sub("", hypothesis.strip())
    unframed = LEADING_REASON.sub("", unframed)
    subject = REASON.split(unframed, maxsplit=1)[0]
    subject = OPENING.sub("", subject).strip().rstrip(".")
    return " ".join(subject.split()[:MOST_WORDS_IN_PLAIN_NAME]).lower()


def upgrade() -> None:
    """Rename the Formulations still carrying a cut-off name from 0149."""
    connection = op.get_bind()
    rows = connection.execute(
        sa.text("SELECT id, hypothesis, plain_name FROM formulations")
    ).all()
    for row in rows:
        cut_off = FRAMING.match(row.hypothesis.strip()) and (
            row.plain_name == name_0149_gave(row.hypothesis)
        )
        if cut_off:
            connection.execute(
                sa.text("UPDATE formulations SET plain_name = :name WHERE id = :id"),
                {"id": row.id, "name": plain_name_from(row.hypothesis)},
            )


def downgrade() -> None:
    """Leave the names as they are; the cut-off names are not worth restoring."""
