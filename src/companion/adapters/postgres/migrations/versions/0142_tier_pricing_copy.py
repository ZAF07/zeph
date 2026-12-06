"""Pricing Copy names the Tiers, and Home's Plan card shows the User's.

The placeholder plans Free, Plus and Pro are renamed after the Tiers and
their lines rewritten (understand-reflect-act issue 05, GRILL D26). The
slots stay the same and the prices stay. Home's Plan card name and price
now take the User's Tier name and price as `{plan}` and `{price}`. This
removes each of these stored slots only where it still holds its earlier
seed text, so the new seed text loads; a text an Admin wrote stays.

The downgrade does nothing: the earlier text does not come back.

Revision ID: 0142
Revises: 0141
Create Date: 2026-12-06
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0142"
down_revision: str | None = "0141"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

PREVIOUS_COPY_TEXTS = {
    "pricing.free.name": "Free",
    "pricing.free.blurb": "Start your journey with Zeph.",
    "pricing.free.feature_1": "Thoughtful conversations",
    "pricing.free.feature_2": "Basic daily check-ins",
    "pricing.free.feature_3": "Core reflection prompts",
    "pricing.plus.name": "Plus",
    "pricing.plus.blurb": "A proactive companion for real progress.",
    "pricing.plus.feature_1": "Everything in Free",
    "pricing.plus.feature_2": "Proactive check-ins throughout the day",
    "pricing.plus.feature_3": "Goal and habit support",
    "pricing.plus.feature_4": "Longer memory and context",
    "pricing.plus.button": "Start Plus",
    "pricing.pro.name": "Pro",
    "pricing.pro.blurb": "A more personalized and ongoing partnership.",
    "pricing.pro.feature_1": "Everything in Plus",
    "pricing.pro.feature_2": "Deeper long-term insights",
    "pricing.pro.feature_3": "Custom routines and focus areas",
    "pricing.pro.feature_4": "Early access to new features",
    "pricing.pro.button": "Start Pro",
    "home.plan.name": "[PLAN NAME]",
    "home.plan.price": "· [PRICE] /month",
}


def upgrade() -> None:
    """Remove each stored slot where it still holds its earlier seed text."""
    connection = op.get_bind()
    for key, previous_text in PREVIOUS_COPY_TEXTS.items():
        connection.execute(
            sa.text("DELETE FROM copy_slots WHERE key = :key AND text = :text"),
            {"key": key, "text": previous_text},
        )


def downgrade() -> None:
    """Do nothing: the earlier text does not come back."""
