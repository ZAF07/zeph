from dataclasses import replace
from datetime import UTC, datetime, timedelta
from uuid import uuid4

from sqlalchemy import Engine, text

from companion.adapters.postgres.database import migrate
from companion.adapters.postgres.repositories import build_postgres_repositories
from companion.core.curiosities import (
    DueCuriosities,
    NumberedCuriosity,
    describe_due_curiosities,
    due_curiosities,
)
from companion.core.models import (
    Curiosity,
    CuriosityAim,
    CuriosityChanges,
    CuriositySensitivity,
    CuriosityState,
    Feature,
    HowSure,
    User,
)
from companion.core.reply_plan import read_curiosities_to_raise
from tests.test_curiosities_ask_by_migration import add_curiosity
from tests.test_curiosities_ask_by_migration import add_user as add_user_in_sql
from tests.test_reply_tools import NOW, add_user, snapshot_for
from tests.test_understanding_migrations import downgrade_to

USER = User(id=uuid4(), auth_id="user_weighed", email=None, created_at=NOW)
TODAY = NOW.date()
EVERY_PATTERN_FEATURE = (
    Feature.CURIOSITIES,
    Feature.PATTERN_NOTICING,
    Feature.PATTERN_EXPLORING,
    Feature.PATTERN_SHARING,
)


def waiting(
    question: str,
    days_ago: int,
    aim: CuriosityAim = CuriosityAim.LOOK_BACK,
    last_day_in: int | None = None,
    guess: str | None = None,
) -> Curiosity:
    """Make a waiting Curiosity saved some days ago.

    Args:
        question: What it asks.
        days_ago: How long ago it was saved.
        aim: What it is trying to learn.
        last_day_in: In how many days its last day to ask is; None for none.
        guess: Zeph's guess; None for a plain Curiosity.

    Returns:
        The Curiosity, with no "not before" day.
    """
    return Curiosity(
        id=uuid4(),
        user_id=USER.id,
        question=question,
        why="To learn.",
        not_before=None,
        sensitivity=CuriositySensitivity.LOW,
        state=CuriosityState.WAITING,
        created_at=NOW - timedelta(days=days_ago),
        aim=aim,
        not_after=None if last_day_in is None else TODAY + timedelta(days=last_day_in),
        guess=guess,
        how_sure=HowSure.LOW if guess else None,
    )


def offered(*curiosities: Curiosity, per_reply: int = 1) -> DueCuriosities:
    """Offer the Curiosities to a reply, numbered in the order given.

    Args:
        *curiosities: The Curiosities, in the order they are listed.
        per_reply: The most one reply may ask.

    Returns:
        The due Curiosities, with 3 left for the Conversation.
    """
    return DueCuriosities(
        offered=tuple(
            NumberedCuriosity(number, curiosity)
            for number, curiosity in enumerate(curiosities, start=1)
        ),
        raised_here=0,
        per_conversation=3,
        per_reply=per_reply,
    )


def test_due_curiosities_go_last_day_today_tomorrow_then_agenda_guesses_the_rest() -> (
    None
):
    plain_old = waiting("Plain, old?", 9)
    plain_new = waiting("Plain, new?", 1)
    last_day_in_a_week = waiting("Last day in a week?", 8, last_day_in=7)
    guess = waiting("A guess?", 2, CuriosityAim.GUESS, guess="they like it")
    agenda_new = waiting("Agenda, new?", 1, CuriosityAim.EXPLORATION)
    agenda_old = waiting("Agenda, old?", 5, CuriosityAim.OPENING)
    last_day_tomorrow = waiting("Last day tomorrow?", 3, last_day_in=1)
    last_day_today = waiting("Last day today?", 1, last_day_in=0)

    due = due_curiosities(
        [
            plain_new,
            agenda_new,
            last_day_today,
            guess,
            plain_old,
            last_day_in_a_week,
            agenda_old,
            last_day_tomorrow,
        ],
        snapshot_for(USER, *EVERY_PATTERN_FEATURE),
    )

    assert [curiosity.question for curiosity in due] == [
        "Last day today?",
        "Last day tomorrow?",
        "Agenda, new?",
        "Agenda, old?",
        "A guess?",
        "Plain, old?",
        "Last day in a week?",
        "Plain, new?",
    ]


def test_predictions_and_starters_go_with_agenda_aims_until_their_last_day() -> None:
    prediction_later = waiting("Prediction?", 1, CuriosityAim.PREDICTION, 5)
    prediction_soon = waiting("Prediction, last day?", 1, CuriosityAim.PREDICTION, 0)
    starter = waiting("Starter?", 2, CuriosityAim.STARTER)
    agenda = waiting("Agenda?", 3, CuriosityAim.EXPLORATION)
    guess = waiting("A guess?", 9, CuriosityAim.GUESS, guess="they like it")
    snapshot = replace(
        snapshot_for(USER, *EVERY_PATTERN_FEATURE),
        user=replace(USER, created_at=NOW),
    )

    due = due_curiosities(
        [guess, prediction_later, starter, agenda, prediction_soon], snapshot
    )

    assert [curiosity.question for curiosity in due] == [
        "Prediction, last day?",
        "Agenda?",
        "Starter?",
        "Prediction?",
        "A guess?",
    ]


def test_each_due_curiosity_line_says_its_last_day_tries_and_whether_agenda() -> None:
    lines = describe_due_curiosities(
        offered(
            waiting("Today?", 1, last_day_in=0),
            waiting("Tomorrow?", 1, last_day_in=1),
            replace(
                waiting("In 4 days?", 1, CuriosityAim.EXPLORATION, 4), times_raised=2
            ),
            replace(waiting("No last day?", 1), times_raised=1),
        ),
        "UTC",
        TODAY,
    ).split("\n")

    assert "Last day to ask: today. Tried 0 times. Agenda aim: no." in lines[0]
    assert "Last day to ask: tomorrow. Tried 0 times." in lines[1]
    assert "Last day to ask: in 4 days. Tried 2 times. Agenda aim: yes." in lines[2]
    assert "Last day to ask" not in lines[3]
    assert "Tried 1 time. Agenda aim: no." in lines[3]


def test_the_per_reply_limit_keeps_the_pick_earliest_in_the_list() -> None:
    first, second = waiting("First?", 1, last_day_in=0), waiting("Second?", 5)
    due = offered(first, second, per_reply=1)

    chosen = read_curiosities_to_raise(
        [{"curiosity": 2, "how": "weave"}, {"curiosity": 1, "how": "weave"}], due
    )

    assert [item.curiosity_id for item in chosen] == [first.id]


def test_raising_a_curiosity_counts_each_try(engine: Engine) -> None:
    repositories = build_postgres_repositories(engine)
    user = add_user(repositories)
    curiosity = replace(waiting("Counted?", 1), user_id=user.id)
    store = repositories.curiosities
    store.save_changes(CuriosityChanges(added=[curiosity], updated=[], reactions={}))

    store.mark_raised([curiosity.id], None, NOW)
    with engine.begin() as connection:
        connection.execute(
            text("UPDATE curiosities SET state = 'waiting' WHERE id = :id"),
            {"id": curiosity.id},
        )
    store.mark_raised([curiosity.id], None, NOW)

    assert [item.times_raised for item in store.list_recently_raised(user.id, 5)] == [2]


def test_curiosities_raised_before_the_count_start_at_one_try(
    engine: Engine, database_url: str
) -> None:
    downgrade_to(database_url, "0120")
    now = datetime.now(UTC)
    try:
        user_id = add_user_in_sql(engine)
        add_curiosity(engine, user_id, "Never asked?", now)
        add_curiosity(engine, user_id, "Asked once?", now, state="raised")
        with engine.begin() as connection:
            connection.execute(
                text(
                    "UPDATE curiosities SET raised_at = :now "
                    "WHERE question = 'Asked once?'"
                ),
                {"now": now},
            )
    finally:
        migrate(database_url)

    with engine.connect() as connection:
        rows = connection.execute(
            text("SELECT question, times_raised FROM curiosities")
        )
        tries = {row.question: row.times_raised for row in rows}
    assert tries == {"Never asked?": 0, "Asked once?": 1}
