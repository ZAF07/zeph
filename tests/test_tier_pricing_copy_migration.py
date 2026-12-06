import pytest
from sqlalchemy import Engine

from companion.adapters.postgres.database import migrate, seed_copy
from tests.conftest import COPY_SEED_FILE
from tests.test_understanding_migrations import downgrade_to
from tests.test_user_memory_always_on_migration import copy_text, set_copy_text

AGREED_PRICING = {
    "pricing.free.name": "Understand",
    "pricing.free.blurb": "Get to know yourself.",
    "pricing.free.price": "S$0",
    "pricing.free.feature_1": "Natural conversations that remember you",
    "pricing.free.feature_2": "Patterns Zeph notices",
    "pricing.free.feature_3": "Possible reasons why, explored together",
    "pricing.free.button": "Get Started",
    "pricing.plus.name": "Reflect",
    "pricing.plus.badge": "Most Popular",
    "pricing.plus.blurb": "See what it means for your life.",
    "pricing.plus.price": "S$12",
    "pricing.plus.feature_1": "Everything in Understand",
    "pricing.plus.feature_2": "Dig into where it comes from",
    "pricing.plus.feature_3": "Reflections in your own words",
    "pricing.plus.feature_4": "Links across your patterns",
    "pricing.plus.button": "Start Reflect",
    "pricing.pro.name": "Act",
    "pricing.pro.blurb": "Make the change you want.",
    "pricing.pro.price": "S$19",
    "pricing.pro.feature_1": "Everything in Reflect",
    "pricing.pro.feature_2": "Practices picked for you",
    "pricing.pro.feature_3": "Plans and follow-ups at times you choose",
    "pricing.pro.feature_4": "Reviews of what's working",
    "pricing.pro.button": "Start Act",
    "home.plan.name": "{plan}",
    "home.plan.price": "· {price} /month",
}
EARLIER_PRICING = {
    "pricing.free.name": "Free",
    "pricing.plus.feature_2": "Proactive check-ins throughout the day",
    "pricing.pro.button": "Start Pro",
    "home.plan.name": "[PLAN NAME]",
    "home.plan.price": "· [PRICE] /month",
}
ADMIN_PLUS_NAME = "Our own plan name"


def migrate_from_0142_with(
    engine: Engine, database_url: str, stored: dict[str, str]
) -> None:
    """Move back to revision 0142, store some Pricing texts, then migrate and seed.

    Args:
        engine: The test database.
        database_url: Its address.
        stored: The Pricing texts to store before migrating, by key.
    """
    seed_copy(engine, COPY_SEED_FILE)
    downgrade_to(database_url, "0142")
    try:
        for key, stored_text in stored.items():
            set_copy_text(engine, key, stored_text)
    finally:
        migrate(database_url)
    seed_copy(engine, COPY_SEED_FILE)


def test_a_fresh_install_gets_the_agreed_pricing(engine: Engine) -> None:
    seed_copy(engine, COPY_SEED_FILE)

    assert {key: copy_text(engine, key) for key in AGREED_PRICING} == AGREED_PRICING


@pytest.mark.parametrize(("key", "earlier_text"), EARLIER_PRICING.items())
def test_an_earlier_seed_pricing_text_reloads(
    engine: Engine, database_url: str, key: str, earlier_text: str
) -> None:
    migrate_from_0142_with(engine, database_url, {key: earlier_text})

    assert copy_text(engine, key) == AGREED_PRICING[key]


def test_an_admin_edited_pricing_slot_is_kept_while_the_others_reload(
    engine: Engine, database_url: str
) -> None:
    migrate_from_0142_with(
        engine,
        database_url,
        {"pricing.plus.name": ADMIN_PLUS_NAME, "pricing.free.name": "Free"},
    )

    assert copy_text(engine, "pricing.plus.name") == ADMIN_PLUS_NAME
    assert copy_text(engine, "pricing.free.name") == "Understand"
