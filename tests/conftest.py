import os
import sys
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, TextIO

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, create_engine, make_url, text
from testcontainers.community.postgres import PostgresContainer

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
    PostgresEvalRunRepository,
    PostgresJudgeSettingsRepository,
)
from companion.adapters.postgres.repositories import build_postgres_repositories
from companion.adapters.seed_yaml import read_seed_yaml
from companion.app import AppDependencies, create_app
from tests.fakes import (
    FakeAuthVerifier,
    FakeChatChannel,
    FakeClock,
    FakeEmbedder,
    FakePhotoViewer,
    FakeScheduler,
    FakeTimer,
    FakeUserWorkQueue,
    FakeWebSearch,
    ScriptedChatModel,
)
from tests.full_run_lock import (
    full_run_lock_path,
    is_full_suite_run,
    take_full_run_lock,
)

WEBHOOK_SECRET = "test-webhook-secret"
BOT_USERNAME = "zeph_test_bot"
DASHBOARD_URL = "http://dashboard.test"
INITIAL_ADMIN_EMAIL = "owner@example.com"
POSTGRES_CONTAINER = pytest.StashKey[PostgresContainer]()
FULL_RUN_LOCK = pytest.StashKey[TextIO]()
os.environ.setdefault("TESTCONTAINERS_DOCKER_SOCKET_OVERRIDE", "/var/run/docker.sock")

SEED_DIR = Path(__file__).parent.parent / "src/companion/seed"
SEED_FILE = SEED_DIR / "platform_settings.yaml"
HELPLINES_SEED_FILE = SEED_DIR / "helplines.yaml"
COPY_SEED_FILE = SEED_DIR / "copy.yaml"
MEMORY_CATEGORIES_SEED_FILE = SEED_DIR / "memory_categories.yaml"
CHECK_IN_KINDS_SEED_FILE = SEED_DIR / "check_in_kinds.yaml"
NEEDS_SEED_FILE = SEED_DIR / "needs.yaml"
MOVES_SEED_FILE = SEED_DIR / "moves.yaml"
JUDGE_SEED_FILE = SEED_DIR / "evals" / "judge.yaml"
KNOWLEDGE_BASE_SEED_FILE = SEED_DIR / "knowledge_base.yaml"


class CompanionTestClient(TestClient):
    """A test client that can also reach the test database for setup."""

    def __init__(self, app: Any, engine: Engine, timer: FakeTimer) -> None:
        """Wrap the app and remember the test database and timer."""
        super().__init__(app)
        self.engine = engine
        self.timer = timer


def pytest_configure(config: pytest.Config) -> None:
    """Make a whole-suite run wait its turn behind another worktree's.

    Args:
        config: This pytest process's config, which keeps the held lock.
    """
    full_suite_run = is_full_suite_run(
        test_paths=(
            []
            if config.args_source == pytest.Config.ArgsSource.TESTPATHS
            else list(config.args)
        ),
        invocation_dir=config.invocation_params.dir,
        tests_folder=Path(__file__).parent,
        worker_count=config.getoption("numprocesses", default=None),
        is_xdist_worker=hasattr(config, "workerinput"),
    )
    if not full_suite_run:
        return
    lock_path = full_run_lock_path()
    if lock_path is not None:
        config.stash[FULL_RUN_LOCK] = take_full_run_lock(lock_path, sys.stderr)


def pytest_unconfigure(config: pytest.Config) -> None:
    """Stop the test run's Postgres, then let the next full run go.

    Args:
        config: This pytest process's config, which keeps the container and
            the full-run lock.
    """
    postgres = config.stash.get(POSTGRES_CONTAINER, None)
    if postgres is not None:
        postgres.stop()
    held_lock = config.stash.get(FULL_RUN_LOCK, None)
    if held_lock is not None:
        held_lock.close()


@pytest.hookimpl(optionalhook=True)
def pytest_configure_node(node: Any) -> None:
    """Hand a starting pytest-xdist worker the test run's Postgres URL.

    Args:
        node: The worker being started.
    """
    node.workerinput["shared_postgres_url"] = shared_postgres_url(node.config)


def throwaway_postgres() -> PostgresContainer:
    """A test Postgres with pgvector that leaves nothing on disk.

    Its data lives in memory (tmpfs at the data folder), so Docker makes no
    volume for it, and nothing is left behind even if a run is killed. The
    tmpfs is capped at 2 GB (a full run peaks near 650 MB), so a runaway
    fails with "no space" rather than using up the Docker VM's memory.

    Every worker migrates its own database from empty at the start of a
    run, each in one transaction, and all of them share the server's lock
    table. With the default of 64 locks per transaction a full run ran out
    ("out of shared memory") once there were 165 migrations, so it gets 256.

    It is thrown away after the run, so it skips the writes that only guard
    against a crash (fsync, synchronous commit, full page writes).

    Returns:
        The container, not started yet.
    """
    postgres = PostgresContainer("pgvector/pgvector:pg16", driver="psycopg")
    return postgres.with_tmpfs_mount(
        "/var/lib/postgresql/data", "size=2g"
    ).with_command(
        "postgres -c max_locks_per_transaction=256 "
        "-c fsync=off -c synchronous_commit=off -c full_page_writes=off"
    )


def shared_postgres_url(config: pytest.Config) -> str:
    """The URL of the test run's one throwaway Postgres with pgvector.

    The main pytest process starts it the first time it is asked for, so a
    run that needs no database starts no container. Parallel workers
    (pytest-xdist) are handed its URL, so a run uses one container however
    many workers it has.

    Args:
        config: This pytest process's config.

    Returns:
        The URL of the Postgres server.
    """
    if hasattr(config, "workerinput"):
        url: str = config.workerinput["shared_postgres_url"]
        return url
    if POSTGRES_CONTAINER not in config.stash:
        postgres = throwaway_postgres()
        postgres.start()
        config.stash[POSTGRES_CONTAINER] = postgres
    return config.stash[POSTGRES_CONTAINER].get_connection_url()


def worker_database_name(worker_id: str) -> str:
    """Name of the database one pytest process runs its tests against.

    Args:
        worker_id: The pytest-xdist worker id, or "master" when not parallel.

    Returns:
        A database name only this process uses.
    """
    return f"companion_test_{worker_id}"


@pytest.fixture(scope="session")
def database_url(request: pytest.FixtureRequest, worker_id: str) -> str:
    """Make this process its own empty database and run migrations once.

    Each parallel worker gets its own database in the shared Postgres, so
    tests in different workers never see each other's data.

    Args:
        request: The fixture request, which gives this process's config.
        worker_id: The pytest-xdist worker id, or "master" when not parallel.

    Returns:
        The URL of this process's migrated database.
    """
    server_url = make_url(shared_postgres_url(request.config))
    database_name = worker_database_name(worker_id)
    server_engine = create_engine(server_url, isolation_level="AUTOCOMMIT")
    try:
        with server_engine.connect() as connection:
            connection.execute(text(f'DROP DATABASE IF EXISTS "{database_name}"'))
            connection.execute(text(f'CREATE DATABASE "{database_name}"'))
    finally:
        server_engine.dispose()
    worker_database_url = server_url.set(database=database_name).render_as_string(
        hide_password=False
    )
    migrate(worker_database_url)
    return worker_database_url


@pytest.fixture
def engine(database_url: str) -> Iterator[Engine]:
    """Give each test an empty, freshly seeded database."""
    engine = create_engine(database_url)
    with engine.begin() as connection:
        connection.execute(
            text(
                "TRUNCATE users, telegram_connections, connection_tokens, "
                "conversations, conversation_messages, platform_settings, copy_slots, "
                "helplines, safeguard_events, memory_categories, memory_items, "
                "day_summaries, frameworks, knowledge_items, sources, "
                "daily_usage, stickers, check_in_kinds, check_ins, "
                "feature_switches, user_feature_switches, everyone_tier, user_tiers, "
                "shared_photos, "
                "personal_stickers, pending_auth_account_deletions, needs, moves, "
                "eval_cases, eval_runs, eval_images, eval_judge_settings, life_areas "
                "CASCADE"
            )
        )
    seed_platform_settings(engine, SEED_FILE)
    seed_copy(engine, COPY_SEED_FILE)
    seed_helplines(engine, HELPLINES_SEED_FILE)
    seed_memory_categories(engine, MEMORY_CATEGORIES_SEED_FILE)
    seed_check_in_kinds(engine, CHECK_IN_KINDS_SEED_FILE)
    seed_needs(engine, NEEDS_SEED_FILE)
    seed_moves(engine, MOVES_SEED_FILE, NEEDS_SEED_FILE)
    PostgresJudgeSettingsRepository(engine).add_missing(
        read_seed_yaml(JUDGE_SEED_FILE), datetime.now(UTC)
    )
    yield engine
    engine.dispose()


@pytest.fixture
def clock() -> FakeClock:
    """A fake clock starting at a fixed time."""
    return FakeClock(datetime(2026, 11, 11, 9, 0, tzinfo=UTC))


@pytest.fixture
def chat_channel() -> FakeChatChannel:
    """A chat channel that records what was sent."""
    return FakeChatChannel()


@pytest.fixture
def auth_verifier() -> FakeAuthVerifier:
    """An auth verifier that accepts tokens it handed out."""
    return FakeAuthVerifier()


@pytest.fixture
def embedder() -> FakeEmbedder:
    """An embedder that turns words into vectors, with no model."""
    return FakeEmbedder()


@pytest.fixture
def web_search() -> FakeWebSearch:
    """A web search that returns set results, with no service behind it."""
    return FakeWebSearch()


@pytest.fixture
def photo_viewer() -> FakePhotoViewer:
    """A photo viewer that returns scripted descriptions, with no model."""
    return FakePhotoViewer()


@pytest.fixture
def scheduler() -> FakeScheduler:
    """A scheduler whose ticks tests run by hand."""
    return FakeScheduler()


@pytest.fixture
def timer() -> FakeTimer:
    """A timer whose waiting work tests run by hand."""
    return FakeTimer()


@pytest.fixture
def work_queue() -> FakeUserWorkQueue:
    """A User work queue that runs work right away, unless a test holds it."""
    return FakeUserWorkQueue()


@pytest.fixture
def chat_model(seeded_settings: dict[str, Any]) -> ScriptedChatModel:
    """A chat model that returns scripted replies and answers for each service."""
    return ScriptedChatModel(
        safeguard_prompt=seeded_settings["safeguard_prompt"],
        memory_processing_prompt=seeded_settings["memory_processing_prompt"],
        understanding_prompt=seeded_settings["understanding_prompt"],
        casual_planner_prompt=seeded_settings["casual_planner_prompt"],
        conversation_director_prompt=seeded_settings["conversation_director_prompt"],
        sticker_keeping_prompt=seeded_settings["personal_sticker_keeping_prompt"],
        thread_keeping_prompt=seeded_settings["life_thread_keeping_prompt"],
        portrait_prompt=seeded_settings["portrait_prompt"],
        curiosity_keeping_prompt=seeded_settings["curiosity_keeping_prompt"],
        move_outcome_keeping_prompt=seeded_settings["move_outcome_keeping_prompt"],
        observation_prompt=seeded_settings["observation_prompt"],
        pattern_prompt=seeded_settings["pattern_prompt"],
        formulation_prompt=seeded_settings["formulation_prompt"],
        formulation_at_once_prompt=seeded_settings["formulation_at_once_prompt"],
        life_map_prompt=seeded_settings["life_map_prompt"],
        journey_judging_prompt=seeded_settings["journey_judging_prompt"],
        gap_match_prompt=seeded_settings["gap_match_prompt"],
        journey_follow_up_prompt=seeded_settings["journey_follow_up_prompt"],
        understand_stage_planner_prompt=seeded_settings[
            "understand_stage_planner_prompt"
        ],
        reflect_stage_planner_prompt=seeded_settings["reflect_stage_planner_prompt"],
        act_stage_planner_prompt=seeded_settings["act_stage_planner_prompt"],
        step_check_prompt=seeded_settings["step_check_prompt"],
        journey_check_prompt=seeded_settings["journey_check_prompt"],
        knowledge_fit_check_prompt=seeded_settings["knowledge_fit_check_prompt"],
    )


@pytest.fixture
def client(
    engine: Engine,
    clock: FakeClock,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    auth_verifier: FakeAuthVerifier,
    embedder: FakeEmbedder,
    web_search: FakeWebSearch,
    photo_viewer: FakePhotoViewer,
    scheduler: FakeScheduler,
    timer: FakeTimer,
    work_queue: FakeUserWorkQueue,
) -> Iterator[TestClient]:
    """A test client for the backend wired with fakes and the real database.

    Replies run through the real core services, as in production. Knowledge
    uses the real knowledge base tables with a fake embedder. The
    app is started, so its scheduler has the tick.
    """

    dependencies = AppDependencies(
        repositories=build_postgres_repositories(engine),
        eval_runs=PostgresEvalRunRepository(engine),
        eval_cases=PostgresEvalCaseRepository(engine),
        eval_images=PostgresEvalImageRepository(engine),
        judge_settings=PostgresJudgeSettingsRepository(engine),
        chat_channel=chat_channel,
        chat_model=chat_model,
        photo_viewer=photo_viewer,
        auth_verifier=auth_verifier,
        auth_accounts=auth_verifier,
        embedder=embedder,
        web_search=web_search,
        clock=clock,
        scheduler=scheduler,
        timer=timer,
        work_queue=work_queue,
        telegram_webhook_secret=WEBHOOK_SECRET,
        telegram_bot_username=BOT_USERNAME,
        dashboard_url=DASHBOARD_URL,
        initial_admin_emails=frozenset({INITIAL_ADMIN_EMAIL}),
    )
    with CompanionTestClient(create_app(dependencies), engine, timer) as test_client:
        yield test_client


@pytest.fixture
def seeded_settings() -> dict[str, Any]:
    """The platform settings from the seed file, as a fresh install has them."""
    settings: dict[str, Any] = read_seed_yaml(SEED_FILE)
    return settings
