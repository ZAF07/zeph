import sys
from collections.abc import Callable
from functools import partial
from pathlib import Path

from sqlalchemy import Engine

from companion.adapters.eval_case_seed import read_eval_case_seed, read_eval_image_seed
from companion.adapters.knowledge_seed import read_knowledge_seed
from companion.adapters.postgres.database import (
    load_pattern_catalog,
    migrate,
    seed_check_in_kinds,
    seed_copy,
    seed_helplines,
    seed_memory_categories,
    seed_moves,
    seed_needs,
    seed_platform_settings,
    seed_thought_experiments,
)
from companion.adapters.postgres.eval_repositories import (
    PostgresEvalCaseRepository,
    PostgresEvalImageRepository,
    PostgresJudgeSettingsRepository,
)
from companion.adapters.seed_yaml import read_seed_yaml
from companion.adapters.telegram.chat_channel import TelegramChatChannel
from companion.config import MissingSettingsError, Settings, load_settings
from companion.core.evals.case_seed import add_seed_cases, add_seed_judge_settings
from companion.core.knowledge import KnowledgeService
from companion.core.pattern_catalog import InvalidPatternCatalogError
from companion.main import (
    CHECK_IN_KINDS_SEED_FILE,
    COPY_SEED_FILE,
    EVAL_CASES_DIR,
    EVAL_IMAGES_DIR,
    HELPLINES_SEED_FILE,
    JUDGE_SEED_FILE,
    KNOWLEDGE_SEED_FILE,
    MEMORY_CATEGORIES_SEED_FILE,
    MOVES_SEED_FILE,
    NEEDS_SEED_FILE,
    PATTERN_CATALOG_DIR,
    SEED_FILE,
    THOUGHT_EXPERIMENTS_SEED_FILE,
    build_chat_model,
    build_clock,
    build_database_engine,
    build_embedder,
    build_repositories,
    build_text_extractor,
    build_vector_store,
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


def load_pattern_catalog_or_keep_last(engine: Engine, seed_dir: Path) -> None:
    """Load the Pattern Catalog, or say why not and keep the last one loaded.

    A catalog that can't be loaded must not stop Zeph from replying, so the
    problems are printed and the start goes on with the stored catalog.

    Args:
        engine: The database engine.
        seed_dir: The folder holding one YAML file per Pattern Type.
    """
    try:
        load_pattern_catalog(engine, seed_dir)
    except InvalidPatternCatalogError as error:
        print(
            f"{error}\nThe backend starts with the catalog as it was last loaded.",
            file=sys.stderr,
        )


def prepare() -> None:
    """Get everything ready before the backend starts serving.

    Checks settings, migrates the database, loads seed data (making Copy
    follow its seed file while keeping Admin-edited text, making the Pattern
    Catalog follow its files while keeping past versions, or keeping the last
    catalog loaded when the files can't be loaded, adding new Eval
    Cases by key with their images, and Judge settings not stored yet,
    embedding the starter Knowledge and drafting when each document helps on first run,
    finishing any upload a restart interrupted and saving the text of
    documents uploaded before text was saved) and registers the Telegram
    webhook unless turned off.
    """
    settings = load_settings()
    migrate(settings.database_url)
    engine = build_database_engine(settings)
    seed_platform_settings(engine, SEED_FILE)
    seed_copy(engine, COPY_SEED_FILE)
    load_pattern_catalog_or_keep_last(engine, PATTERN_CATALOG_DIR)
    seed_helplines(engine, HELPLINES_SEED_FILE)
    seed_memory_categories(engine, MEMORY_CATEGORIES_SEED_FILE)
    seed_check_in_kinds(engine, CHECK_IN_KINDS_SEED_FILE)
    seed_needs(engine, NEEDS_SEED_FILE)
    seed_moves(engine, MOVES_SEED_FILE, NEEDS_SEED_FILE)
    seed_thought_experiments(engine, THOUGHT_EXPERIMENTS_SEED_FILE)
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
    knowledge_service = KnowledgeService(
        repositories=build_repositories(settings, engine),
        text_extractor=build_text_extractor(settings),
        embedder=build_embedder(settings),
        vector_store=build_vector_store(settings, engine),
        chat_model=build_chat_model(settings),
        clock=build_clock(settings),
    )
    knowledge_service.ingest_pending()
    knowledge_service.read_missing_texts()
    knowledge_service.seed_starter_set(
        partial(read_knowledge_seed, KNOWLEDGE_SEED_FILE)
    )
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
