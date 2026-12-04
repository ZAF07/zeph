"""User Memory is always on: remove the off setting.

Zeph can't work without User Memory, so it can no longer be turned off
(intelligence-engine issue 05, ADR-0040). Removed: each User's own switch
(`users.user_memory_enabled`), the User Memory Feature's switches for
everyone and for single Users, the "changed in chat" and "changed by an
Admin" marks for it, and the "Memory off" line sent in chat. A User who had
User Memory off, or for whom an Admin had it off, is now treated as on. A
Move that needed User Memory now needs nothing, in `moves` and in the Moves
kept with past Eval Runs.

The settings instructions for replies reload only where no Admin edited
them, so a reply says plainly that memory can't be turned off. The "Memory
off" line is removed; one an Admin edited is logged in full first
(ADR-0029). The Copy slots whose seed text changed reload only where they
still hold the earlier seed text; the removed slots go when the seed
loads. One of them is the "Delete my data" description on Account, which
now names patterns and Day Summaries, as the design reference draws it.
The `memory-off` Settings Eval Case reloads unless an Admin changed it.

The downgrade brings the column back with everyone on; removed switches
and texts don't come back.

Revision ID: 0133
Revises: 0132
Create Date: 2026-12-04
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

from companion.adapters.postgres.eval_case_reload import reload_eval_case_unless_edited
from companion.adapters.postgres.prompt_reload import (
    reload_prompt_unless_edited,
    remove_retired_prompt,
)

revision: str = "0133"
down_revision: str | None = "0132"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

REMOVED_FEATURE = "user_memory"
REMOVED_CHAT_SETTING = "user_memory"
REMOVED_LINE_SEED_HASHES = {
    "memory_off_chat_line": (
        "225cee79803ec12505c4c0ebc51c38da99c6bb64b709bc76f6145f05f35ba230"
    ),
}
CHANGED_PROMPT_SEED_HASHES = {
    "reply_settings_instructions": (
        "67c40a86ce067dca8252fc1d67d15d336a9ca2b8365eb546978f2903b75df25d"
    ),
    "reply_delete_data_instructions": (
        "cc34900e1db5c5079436a9566130a86fcdd4c88b0b18a566f24cf327e2ad67e7"
    ),
}
CHANGED_EVAL_CASE = "memory-off"
PREVIOUS_COPY_TEXTS = {
    "account.delete_data.description": (
        "Removes your messages, memories, the private notes Zeph keeps "
        "to follow up with you, Conversation Summaries, your stickers, "
        "Check-in history and Telegram Connection. Your account stays, "
        "so you can start fresh."
    ),
    "landing.day.memory.title": ("It remembers, with permission."),
    "landing.faq.answer_2": (
        "Zeph remembers what you have told it, with your permission, "
        "and it can reach out first at times you choose. It is built "
        "to ask good questions, and it will disagree with you when "
        "that is more useful than agreeing."
    ),
    "landing.faq.answer_4": (
        "You decide what Zeph remembers, and you can read, remove or "
        "export it from your dashboard. [YOUR DATA HANDLING DETAILS]"
    ),
    "how_it_works.steps.step_1.text": (
        "Sign up on this site and answer a few short questions: what "
        "to call you, what brings you here, and whether Zeph may "
        "remember things and check in on you."
    ),
    "how_it_works.steps.step_4.title": ("It remembers, with your permission"),
    "how_it_works.steps.step_4.tag": ("Your choice"),
    "how_it_works.steps.step_4.text": (
        "If you allow it, Zeph keeps the details that matter, like "
        "your goals and the people you mention, so you never start "
        "from zero. You can read every memory and delete any of them."
    ),
    "how_it_works.dashboard.account.text": (
        "Turn memory off, stop Zeph looking at photos, delete your "
        "data or your account."
    ),
    "onboarding.hello.ai_notice": (
        "I'm an AI, not a person. I can be good company for "
        "thinking, but I'm not a therapist, doctor or crisis "
        "service. If you're ever in danger, please contact local "
        "emergency services or a Helpline."
    ),
    "onboarding.memory.heading": ("Can I remember things?"),
    "home.memory.on_title": ("Memory is on."),
    "memories.about.lead": (
        "Zeph's short picture of you, written from your memories, so "
        "every reply comes from knowing you. Delete it and Zeph "
        "stops using it; it is written again after a later "
        "Conversation, while Memory is on."
    ),
    "memories.about.empty_body": (
        "Zeph writes this a little while after a Conversation ends, while Memory is on."
    ),
    "shared.memory_explanation": (
        "So you don't have to repeat yourself, I can keep meaningful "
        "details: your goals, what helps you, the people you "
        "mention.\n\nYou can see what I remember on your Dashboard and "
        'delete any of it, or tell me "forget that" in chat.\n\nI also '
        "keep a few private notes to follow up with you, like "
        "something to ask about later. You won't see these, and "
        "Delete My Data removes them along with everything else."
    ),
}


def upgrade() -> None:
    """Remove the User Memory off setting and reload the unedited texts."""
    connection = op.get_bind()
    op.drop_column("users", "user_memory_enabled")
    connection.execute(
        sa.text(
            "UPDATE users SET settings_changed_in_chat = "
            "settings_changed_in_chat - :setting, settings_changed_by_admin = "
            "settings_changed_by_admin - :setting"
        ),
        {"setting": REMOVED_CHAT_SETTING},
    )
    for table in ("feature_switches", "user_feature_switches"):
        connection.execute(
            sa.text(f"DELETE FROM {table} WHERE feature = :feature"),
            {"feature": REMOVED_FEATURE},
        )
    connection.execute(
        sa.text(
            "UPDATE moves SET needed_feature = NULL WHERE needed_feature = :feature"
        ),
        {"feature": REMOVED_FEATURE},
    )
    connection.execute(
        sa.text(
            "UPDATE eval_runs SET moves_snapshot = (SELECT jsonb_agg(CASE WHEN "
            "move->>'needed_feature' = :feature THEN jsonb_set(move, "
            "'{needed_feature}', 'null') ELSE move END ORDER BY position) FROM "
            "jsonb_array_elements(moves_snapshot) WITH ORDINALITY AS "
            "moves(move, position)) WHERE moves_snapshot @> "
            "jsonb_build_array(jsonb_build_object('needed_feature', "
            "CAST(:feature AS text)))"
        ),
        {"feature": REMOVED_FEATURE},
    )
    for key, previous_seed_hash in REMOVED_LINE_SEED_HASHES.items():
        remove_retired_prompt(connection, key, previous_seed_hash)
    for key, previous_seed_hash in CHANGED_PROMPT_SEED_HASHES.items():
        reload_prompt_unless_edited(connection, key, previous_seed_hash)
    for key, previous_text in PREVIOUS_COPY_TEXTS.items():
        connection.execute(
            sa.text("DELETE FROM copy_slots WHERE key = :key AND text = :text"),
            {"key": key, "text": previous_text},
        )
    reload_eval_case_unless_edited(connection, CHANGED_EVAL_CASE)


def downgrade() -> None:
    """Bring the column back with everyone on; nothing else comes back."""
    op.add_column(
        "users",
        sa.Column(
            "user_memory_enabled",
            sa.Boolean(),
            nullable=False,
            server_default="true",
        ),
    )
