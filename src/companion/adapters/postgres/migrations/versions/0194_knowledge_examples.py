"""Knowledge versions hold examples and look-alike questions (journey-manager 08).

`knowledge_versions` gains `examples` (each a `move`, `user`, `good`, `bad`
and `why`) and `look_alike_questions` (each a `question` and
`tells_apart_from`). Both are lists, allowed on every knowledge type, and
empty on existing versions. Nothing else is written.

Revision ID: 0194
Revises: 0193
Create Date: 2026-12-13
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0194"
down_revision: str | None = "0193"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Add the two list columns."""
    op.execute(
        """
        ALTER TABLE knowledge_versions
            ADD COLUMN examples jsonb
                CONSTRAINT examples_is_a_list
                CHECK (jsonb_typeof(examples) = 'array'),
            ADD COLUMN look_alike_questions jsonb
                CONSTRAINT look_alike_questions_is_a_list
                CHECK (jsonb_typeof(look_alike_questions) = 'array')
        """
    )


def downgrade() -> None:
    """Remove the two columns."""
    op.execute(
        "ALTER TABLE knowledge_versions "
        "DROP COLUMN examples, DROP COLUMN look_alike_questions"
    )
