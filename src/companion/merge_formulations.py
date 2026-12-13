"""Merge each User's open Formulations that have the same theme and scope.

Owner-run, once, after the deploy that ships one Formulation per theme and
scope (journey-manager issue 02). It writes only to the database its
settings point at. A dry run is the default: it prints each group, the one
kept, the ones merged into it and the Journeys that would end, and changes
nothing. `--apply` makes the changes. A production database is refused
unless `--production` is given, which the owner passes only on the server:

    docker compose exec backend python -m companion.merge_formulations --all
    docker compose exec backend python -m companion.merge_formulations --all --apply

`--user <id>` in place of `--all` runs it for one User.

Each User's grouping is one model call (Formulation model, recorded in the
Model Call Log as a Formulations call).
"""

import argparse
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from urllib.parse import urlparse
from uuid import UUID

from companion.config import load_settings
from companion.core.formulation_merge import FormulationMerger, describe_groups
from companion.core.model_call_log import ModelCallLog, start_trace
from companion.core.models import TraceKind
from companion.core.ports import ChatModel, Clock, PhotoViewer, Repositories
from companion.core.usage import UsageLimiter, UsageRecordingChatModel
from companion.core.user_snapshot import UserSnapshotLoader
from companion.main import (
    build_chat_model,
    build_clock,
    build_database_engine,
    build_photo_viewer,
    build_repositories,
)

LOCAL_HOSTS = ("localhost", "127.0.0.1")
REFUSED = 2


@dataclass(frozen=True)
class MergeDependencies:
    """What the merge runs against.

    Attributes:
        repositories: The database it reads and writes.
        chat_model: Groups the Formulations.
        photo_viewer: Needed by the recording chat model; never used.
        clock: Tells the current time.
        is_production: Whether the database is production's.
    """

    repositories: Repositories
    chat_model: ChatModel
    photo_viewer: PhotoViewer
    clock: Clock
    is_production: bool


def is_production_dashboard(dashboard_url: str) -> bool:
    """Say whether settings point at production, by their Dashboard address.

    Args:
        dashboard_url: The Dashboard's address from the settings.

    Returns:
        True unless the Dashboard is on this machine.
    """
    return urlparse(dashboard_url).hostname not in LOCAL_HOSTS


def read_arguments(arguments: Sequence[str]) -> argparse.Namespace:
    """Read the command line.

    Args:
        arguments: The command-line arguments.

    Returns:
        The User or all Users, whether to apply, and whether production is
        allowed.
    """
    parser = argparse.ArgumentParser(
        prog="merge_formulations",
        description="Merge open Formulations with the same theme and scope.",
    )
    who = parser.add_mutually_exclusive_group(required=True)
    who.add_argument("--user", type=UUID, help="one User's ID")
    who.add_argument("--all", action="store_true", help="every User")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--dry-run",
        action="store_true",
        help="print the groups and change nothing (the default)",
    )
    mode.add_argument(
        "--apply", action="store_true", help="make the changes (default: dry run)"
    )
    parser.add_argument(
        "--production",
        action="store_true",
        help="allow a production database; only the owner, on the server",
    )
    return parser.parse_args(list(arguments))


def run(
    arguments: Sequence[str],
    dependencies: MergeDependencies,
    write: Callable[[str], None],
) -> int:
    """Find each User's duplicate Formulations, print them and merge them if asked.

    Args:
        arguments: The command-line arguments.
        dependencies: What the merge runs against.
        write: Prints one block of text.

    Returns:
        The exit code: 0 when done, 2 when a production database is
        refused.
    """
    parsed = read_arguments(arguments)
    if dependencies.is_production and not parsed.production:
        write(
            "Refused: this is a production database. Only the owner runs this "
            "there, on the server, with --production."
        )
        return REFUSED
    repositories, clock = dependencies.repositories, dependencies.clock
    chat_model = UsageRecordingChatModel(
        dependencies.chat_model,
        dependencies.photo_viewer,
        UsageLimiter(repositories, clock),
        ModelCallLog(
            repositories, clock, content_for_everyone=False, developer_logs=False
        ),
        clock,
    )
    merger = FormulationMerger(repositories, chat_model, clock)
    user_ids = (
        [parsed.user]
        if parsed.user is not None
        else [overview.user.id for overview in repositories.users.list_overviews()]
    )
    settings = repositories.platform_settings.load()
    snapshots = UserSnapshotLoader(repositories, clock)
    write("Applying the merge." if parsed.apply else "Dry run: nothing is changed.")
    for user_id in user_ids:
        snapshot = snapshots.find(
            user_id, settings, start_trace(TraceKind.CONVERSATION_END)
        )
        if snapshot is None:
            write(f"\nUser {user_id}: not found.")
            continue
        groups = merger.find_groups(snapshot)
        write(
            f"\nUser {user_id} ({snapshot.user.name or 'no name'}):\n"
            f"{describe_groups(groups)}"
        )
        if parsed.apply:
            merger.apply(user_id, groups, settings)
    return 0


def main() -> None:
    """Run the merge against the database the settings point at."""
    settings = load_settings()
    engine = build_database_engine(settings)
    dependencies = MergeDependencies(
        repositories=build_repositories(settings, engine),
        chat_model=build_chat_model(settings),
        photo_viewer=build_photo_viewer(settings),
        clock=build_clock(settings),
        is_production=is_production_dashboard(settings.dashboard_url),
    )
    sys.exit(run(sys.argv[1:], dependencies, print))


if __name__ == "__main__":
    main()
