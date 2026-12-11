from sqlalchemy import Engine

from companion.adapters.postgres.database import seed_copy
from tests.conftest import COPY_SEED_FILE
from tests.migration_helpers import copy_text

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


def test_a_fresh_install_gets_the_agreed_pricing(engine: Engine) -> None:
    seed_copy(engine, COPY_SEED_FILE)

    assert {key: copy_text(engine, key) for key in AGREED_PRICING} == AGREED_PRICING
