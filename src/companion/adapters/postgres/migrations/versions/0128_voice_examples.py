"""Zeph's voice is shown by example in the Persona.

`persona` gains "How you sound": traits of Zeph's voice, each with a "not
this" and a "like this" example, marked for feel only (Zeph more intentional
issue 06). The Persona is read by the Reply and Check-ins, so both sound the
same. It reloads only where no Admin edited it (ADR-0029); the owner merges
an edited prod Persona by hand (docs/PROMPT_EDITS_AND_DEPLOYS_GUIDE.md).

Revision ID: 0128
Revises: 0127
Create Date: 2026-12-02
"""

from collections.abc import Sequence

from alembic import op

from companion.adapters.postgres.prompt_reload import reload_prompt_unless_edited

revision: str = "0128"
down_revision: str | None = "0127"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

PREVIOUS_SEED_HASHES = {
    "persona": "f329acff657664cd7cc867c4d01dd9852b9e30f16f3ac57454fc9c743e3ad933",
}


def upgrade() -> None:
    """Reload the Persona where no Admin edited it."""
    for key, previous_seed_hash in PREVIOUS_SEED_HASHES.items():
        reload_prompt_unless_edited(op.get_bind(), key, previous_seed_hash)


def downgrade() -> None:
    """Leave the Persona as it is."""
