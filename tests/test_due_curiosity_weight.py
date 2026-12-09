from dataclasses import replace
from datetime import UTC, datetime, timedelta
from uuid import uuid4

from sqlalchemy import Engine, text

from companion.adapters.postgres.database import migrate
from companion.adapters.postgres.repositories import build_postgres_repositories
from companion.core.casual_planner import read_curiosities_to_raise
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
from tests.test_curiosities_ask_by_migration import add_curiosity
from tests.test_curiosities_ask_by_migration import add_user as add_user_in_sql
from tests.test_reply_tools import NOW, add_user, snapshot_for
from tests.test_understanding_migrations import downgrade_to

USER = User(id=uuid4(), auth_id="user_weighed", email=None, created_at=NOW)
TODAY = NOW.date()
CURIOSITIES_ON = (Feature.CURIOSITIES,)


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


def test_due_curiosities_go_last_day_today_tomorrow_guesses_then_the_rest() -> None:
    plain_old = waiting("Plain, old?", 9)
    plain_new = waiting("Plain, new?", 1)
    last_day_in_a_week = waiting("Last day in a week?", 8, last_day_in=7)
    guess = waiting("A guess?", 2, CuriosityAim.GUESS, guess="they like it")
    gap_new = waiting("Gap, new?", 1, CuriosityAim.LIFE_MAP)
    gap_old = waiting("Gap, old?", 5, CuriosityAim.FILL_A_GAP)
    last_day_tomorrow = waiting("Last day tomorrow?", 3, last_day_in=1)
    last_day_today = waiting("Last day today?", 1, last_day_in=0)

    due = due_curiosities(
        [
            plain_new,
            gap_new,
            last_day_today,
            guess,
            plain_old,
            last_day_in_a_week,
            gap_old,
            last_day_tomorrow,
        ],
        snapshot_for(USER, *CURIOSITIES_ON),
    )

    assert [curiosity.question for curiosity in due] == [
        "Last day today?",
        "Last day tomorrow?",
        "A guess?",
        "Plain, old?",
        "Last day in a week?",
        "Plain, new?",
        "Gap, old?",
        "Gap, new?",
    ]


def test_a_life_map_curiosity_is_never_due_for_a_check_in() -> None:
    plain = waiting("Plain?", 2)
    gap = waiting("Gap?", 3, CuriosityAim.LIFE_MAP)
    snapshot = snapshot_for(USER, *CURIOSITIES_ON)

    for_a_reply = due_curiosities([plain, gap], snapshot)
    for_a_check_in = due_curiosities([plain, gap], snapshot, for_check_in=True)

    assert [curiosity.question for curiosity in for_a_reply] == ["Plain?", "Gap?"]
    assert [curiosity.question for curiosity in for_a_check_in] == ["Plain?"]


def test_a_journey_invitation_weighs_with_guesses_and_never_goes_to_a_check_in() -> (
    None
):
    plain = waiting("Plain?", 9)
    gap = waiting("Gap?", 9, CuriosityAim.LIFE_MAP)
    invitation = waiting("Invite?", 1, CuriosityAim.JOURNEY_INVITATION)
    snapshot = snapshot_for(USER, *CURIOSITIES_ON)

    for_a_reply = due_curiosities([gap, plain, invitation], snapshot)
    for_a_check_in = due_curiosities(
        [gap, plain, invitation], snapshot, for_check_in=True
    )

    assert [c.question for c in for_a_reply] == ["Invite?", "Plain?", "Gap?"]
    assert [c.question for c in for_a_check_in] == ["Plain?"]


def test_each_due_curiosity_line_says_its_last_day_and_tries() -> None:
    lines = describe_due_curiosities(
        offered(
            waiting("Today?", 1, last_day_in=0),
            waiting("Tomorrow?", 1, last_day_in=1),
            replace(waiting("In 4 days?", 1, last_day_in=4), times_raised=2),
            replace(waiting("No last day?", 1), times_raised=1),
        ),
        "UTC",
        TODAY,
    ).split("\n")

    assert "Last day to ask: today. Tried 0 times." in lines[0]
    assert "Last day to ask: tomorrow. Tried 0 times." in lines[1]
    assert "Last day to ask: in 4 days. Tried 2 times." in lines[2]
    assert "Last day to ask" not in lines[3]
    assert "Tried 1 time." in lines[3]
    assert "Agenda" not in "\n".join(lines)


def test_a_fill_a_gap_line_tells_the_casual_planner_to_wait_for_their_opening() -> None:
    [line] = describe_due_curiosities(
        offered(waiting("Gap?", 1, CuriosityAim.FILL_A_GAP)), "UTC", TODAY
    ).split("\n")

    assert (
        "Aim: a part of their life Zeph knows little about. Ask it only when "
        "their own latest message opens this topic; never jump to it." in line
    )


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
