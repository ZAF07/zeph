import sys
from collections.abc import Callable

from companion.adapters.eval_case_seed import read_eval_case_seed, read_eval_image_seed
from companion.adapters.postgres.approved_knowledge import load_approved_knowledge
from companion.adapters.postgres.database import (
    migrate,
    seed_check_in_kinds,
    seed_copy,
    seed_helplines,
    seed_memory_categories,
    seed_moves,
    seed_needs,
    seed_platform_settings,
)
from companion.adapters.postgres.eval_repositories import (
    PostgresEvalCaseRepository,
    PostgresEvalImageRepository,
    PostgresJudgeSettingsRepository,
)
from companion.adapters.postgres.knowledge_base_seed import seed_knowledge_base
from companion.adapters.seed_yaml import read_seed_yaml
from companion.adapters.telegram.chat_channel import TelegramChatChannel
from companion.config import MissingSettingsError, Settings, load_settings
from companion.core.evals.case_seed import add_seed_cases, add_seed_judge_settings
from companion.main import (
    APPROVED_KNOWLEDGE_DIR,
    CHECK_IN_KINDS_SEED_FILE,
    COPY_SEED_FILE,
    EVAL_CASES_DIR,
    EVAL_IMAGES_DIR,
    HELPLINES_SEED_FILE,
    JUDGE_SEED_FILE,
    KNOWLEDGE_BASE_SEED_FILE,
    MEMORY_CATEGORIES_SEED_FILE,
    MOVES_SEED_FILE,
    NEEDS_SEED_FILE,
    SEED_FILE,
    build_clock,
    build_database_engine,
    build_embedder,
)


def register_telegram_webhook(
    settings: Settings, register_webhook: Callable[[str, str], None]
) -> None:
    """Point the bot's Telegram webhook at this backend, unless turned off.

    Only one stack can own the bot's webhook, so worktree stacks set
    `TELEGRAM_WEBHOOK_REGISTER=false` and leave it with the main stack.

    Args:
        settings: The settings holding the webhook address, secret and switch.
        register_webhook: Registers a webhook URL with its secret token.
    """
    if not settings.telegram_webhook_register:
        print("Telegram webhook registration is turned off; skipping it")
        return
    webhook_url = f"{settings.webhook_base_url.rstrip('/')}/telegram/webhook"
    register_webhook(webhook_url, settings.telegram_webhook_secret)
    print(f"Telegram webhook registered at {webhook_url}")


def load_dev_knowledge_seed(settings: Settings, load_seed: Callable[[], None]) -> None:
    """Load the dev knowledge seed, unless turned off as in production.

    It is off unless `LOAD_KNOWLEDGE_SEED=true`, so production never gets the
    hand-written dev entries; the owner's pipeline fills the knowledge base
    there.

    Args:
        settings: The settings holding the switch.
        load_seed: Loads the dev knowledge seed into the database.
    """
    if not settings.load_knowledge_seed:
        print("The dev knowledge seed is turned off; skipping it")
        return
    load_seed()
    print("Dev knowledge seed loaded")


def prepare() -> None:
    """Get everything ready before the backend starts serving.

    Checks settings, migrates the database, loads seed data (making Copy
    follow its seed file while keeping Admin-edited text, adding new Eval
    Cases by key with their images, and Judge settings not stored yet,
    and, outside production where `LOAD_KNOWLEDGE_SEED` is on, the dev
    knowledge seed), loads the owner's approved knowledge in every
    environment, and registers the Telegram webhook unless turned off.
    """
    settings = load_settings()
    migrate(settings.database_url)
    engine = build_database_engine(settings)
    seed_platform_settings(engine, SEED_FILE)
    seed_copy(engine, COPY_SEED_FILE)
    seed_helplines(engine, HELPLINES_SEED_FILE)
    seed_memory_categories(engine, MEMORY_CATEGORIES_SEED_FILE)
    seed_check_in_kinds(engine, CHECK_IN_KINDS_SEED_FILE)
    seed_needs(engine, NEEDS_SEED_FILE)
    seed_moves(engine, MOVES_SEED_FILE, NEEDS_SEED_FILE)
    seed_cases = read_eval_case_seed(EVAL_CASES_DIR, EVAL_IMAGES_DIR)
    add_seed_cases(
        PostgresEvalCaseRepository(engine),
        PostgresEvalImageRepository(engine),
        seed_cases,
        read_eval_image_seed(seed_cases, EVAL_IMAGES_DIR),
        build_clock(settings),
    )
    add_seed_judge_settings(
        PostgresJudgeSettingsRepository(engine),
        read_seed_yaml(JUDGE_SEED_FILE),
        build_clock(settings),
    )
    load_dev_knowledge_seed(
        settings,
        lambda: seed_knowledge_base(
            engine,
            KNOWLEDGE_BASE_SEED_FILE,
            build_embedder(settings),
            build_clock(settings),
        ),
    )
    for outcome in load_approved_knowledge(
        engine, APPROVED_KNOWLEDGE_DIR, build_embedder(settings)
    ):
        print(f"Approved knowledge {outcome.slug}: {outcome.action} v{outcome.version}")
    engine.dispose()
    register_telegram_webhook(
        settings, TelegramChatChannel(settings.telegram_bot_token).register_webhook
    )


if __name__ == "__main__":
    try:
        prepare()
    except MissingSettingsError as error:
        print(error, file=sys.stderr)
        sys.exit(1)
