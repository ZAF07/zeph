"""The Life Map: area tags, what Zeph knows and is missing per life area.

Adds `life_areas` (text[]) to `memory_items` and `life_threads`: the parts
of life each is about, set by the step that saves it; rows kept before
this stay untagged. Adds `life_map_areas`, one row per User and life area
with what Zeph knows (`known`) and the checklist points still missing
(`missing`), and `life_areas`, which holds an Admin's name and description
for a life area (areas never edited have no row; their wording is fixed in
code). Adds `curiosities.life_area`, the area a Life Map Curiosity asks
about. Fill a gap Curiosities already saved are left as they are.

Reloads `memory_processing_prompt` and `life_thread_keeping_prompt` (they
now tag with life areas) and `reply_plan_prompt` (its Fill a gap line now
speaks of Life Map Curiosities), each only where no Admin edited it
(understand-reflect-act issue 03).

Revision ID: 0139
Revises: 0138
Create Date: 2026-12-05
"""

from collections.abc import Sequence

from alembic import op

from companion.adapters.postgres.prompt_reload import reload_prompt_unless_edited

revision: str = "0139"
down_revision: str | None = "0138"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

PREVIOUS_SEED_HASHES = {
    "memory_processing_prompt": (
        "107d899f49b9e35db362ca8e3ddef7006ac37def534f82681126f781f3eb5733"
    ),
    "life_thread_keeping_prompt": (
        "b80fa3a8ab3364ced2db41d040d7f2f2dc6ad380952ac39a64520da83a7a53f6"
    ),
    "reply_plan_prompt": (
        "e5d5eab130c75bfd6bd249fe5e074e2d1e02f3c5443474ec8687433b3e1515f2"
    ),
}


def upgrade() -> None:
    """Add the tags, the Life Map tables and the Curiosity's area; reload prompts."""
    op.execute(
        "ALTER TABLE memory_items ADD COLUMN life_areas text[] NOT NULL DEFAULT '{}'"
    )
    op.execute(
        "ALTER TABLE life_threads ADD COLUMN life_areas text[] NOT NULL DEFAULT '{}'"
    )
    op.execute("ALTER TABLE curiosities ADD COLUMN life_area text")
    op.execute(
        """
        CREATE TABLE life_areas (
            area text PRIMARY KEY,
            name text NOT NULL,
            description text NOT NULL
        )
        """
    )
    op.execute(
        """
        CREATE TABLE life_map_areas (
            user_id uuid NOT NULL REFERENCES users (id) ON DELETE CASCADE,
            area text NOT NULL,
            known text NOT NULL,
            missing text[] NOT NULL,
            updated_at timestamptz NOT NULL,
            PRIMARY KEY (user_id, area)
        )
        """
    )
    for key, previous_seed_hash in PREVIOUS_SEED_HASHES.items():
        reload_prompt_unless_edited(op.get_bind(), key, previous_seed_hash)


def downgrade() -> None:
    """Drop the Life Map tables, the tags and the Curiosity's area."""
    op.execute("DROP TABLE life_map_areas")
    op.execute("DROP TABLE life_areas")
    op.execute("ALTER TABLE curiosities DROP COLUMN life_area")
    op.execute("ALTER TABLE life_threads DROP COLUMN life_areas")
    op.execute("ALTER TABLE memory_items DROP COLUMN life_areas")
