import json
from datetime import UTC, datetime
from typing import Any
from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy import Engine, text

from companion.core.curiosities import (
    fill_a_gap_curiosity,
    fill_a_gap_question,
    gap_to_fill,
)
from companion.core.models import (
    Curiosity,
    CuriosityAim,
    CuriositySensitivity,
    CuriosityState,
    GuessKind,
    MemoryCategory,
    MemoryItem,
    MemorySource,
)
from tests.fakes import (
    FakeAuthVerifier,
    FakeChatChannel,
    FakeClock,
    FakeScheduler,
    ScriptedChatModel,
    without_times,
)
from tests.telegram_helpers import connect_telegram
from tests.test_curiosities import (
    end_conversation,
    reply_plan_sees,
)
from tests.test_curiosity_check_in import (
    WONDERING_OFFERED,
    check_in_model_saw,
    set_up_user_with_due_curiosities,
)

NOW = datetime(2026, 12, 4, 9, 0, tzinfo=UTC)
USER_ID = uuid4()
LIFE = MemoryCategory(uuid4(), "Life details", "Facts.", False, False, 0)
PEOPLE = MemoryCategory(
    uuid4(), "Relationships", "The people in their life.", False, False, 1
)
GOALS = MemoryCategory(uuid4(), "Goals", "What they work towards.", False, False, 2)
OLD = MemoryCategory(uuid4(), "Old", "No longer used.", False, True, 3)
CATEGORIES = [LIFE, PEOPLE, GOALS, OLD]
RELATIONSHIPS_GAP = (
    "What would they tell you about this part of their life: Relationships?"
)
GOALS_GAP = "What would they tell you about this part of their life: Goals?"
LIFE_DETAILS_GAP = (
    "What would they tell you about this part of their life: Life details?"
)


def items_in(category: MemoryCategory, count: int) -> list[MemoryItem]:
    """Make a number of the User's Memory Items in one category."""
    return [
        MemoryItem(
            id=uuid4(),
            user_id=USER_ID,
            category_id=category.id,
            content=f"Fact {number}",
            source=MemorySource.CONVERSATION,
            source_conversation_id=None,
            created_at=NOW,
            updated_at=NOW,
        )
        for number in range(count)
    ]


def curiosity(question: str, aim: CuriosityAim, state: CuriosityState) -> Curiosity:
    """Make one of the User's Curiosities."""
    return Curiosity(
        id=uuid4(),
        user_id=USER_ID,
        question=question,
        why="",
        not_before=None,
        sensitivity=CuriositySensitivity.LOW,
        state=state,
        created_at=NOW,
        aim=aim,
    )


def test_the_gap_is_the_category_with_the_fewest_items_first_in_order_on_a_tie() -> (
    None
):
    items = items_in(LIFE, 2) + items_in(GOALS, 1)

    assert gap_to_fill(CATEGORIES, items, [], []) == PEOPLE
    assert gap_to_fill(CATEGORIES, items + items_in(PEOPLE, 2), [], []) == GOALS


def test_no_gap_is_picked_while_one_is_waiting() -> None:
    waiting = [curiosity(GOALS_GAP, CuriosityAim.FILL_A_GAP, CuriosityState.WAITING)]

    assert gap_to_fill(CATEGORIES, [], waiting, []) is None


def test_an_archived_category_or_one_known_well_is_never_a_gap() -> None:
    items = items_in(LIFE, 3) + items_in(PEOPLE, 3) + items_in(GOALS, 3)

    assert gap_to_fill(CATEGORIES, items, [], []) is None


def test_a_gap_they_asked_to_drop_is_never_picked_again() -> None:
    dropped = [
        curiosity(RELATIONSHIPS_GAP, CuriosityAim.FILL_A_GAP, CuriosityState.RAISED)
    ]

    assert gap_to_fill(CATEGORIES, items_in(LIFE, 2), [], dropped) == GOALS


def test_a_fill_a_gap_curiosity_waits_any_day_for_the_user_to_open_the_topic() -> None:
    gap = fill_a_gap_curiosity(PEOPLE, USER_ID, NOW)

    assert gap.question == fill_a_gap_question(PEOPLE) == RELATIONSHIPS_GAP
    assert gap.aim == CuriosityAim.FILL_A_GAP
    assert gap.goal == PEOPLE.description
    assert gap.state == CuriosityState.WAITING
    assert (gap.not_before, gap.not_after) == (None, None)
    assert gap.guess_kind == GuessKind.NONE


def gaps(engine: Engine) -> list[dict[str, Any]]:
    """Read every saved Fill a gap Curiosity, oldest first."""
    with engine.connect() as connection:
        return [
            dict(row)
            for row in connection.execute(
                text(
                    "SELECT * FROM curiosities WHERE aim = 'fill_a_gap' "
                    "ORDER BY position"
                )
            ).mappings()
        ]


def test_a_conversation_end_writes_one_fill_a_gap_curiosity_for_the_least_known_part(
    client: TestClient,
    engine: Engine,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    clock: FakeClock,
    scheduler: FakeScheduler,
    seeded_settings: dict[str, Any],
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)

    end_conversation(
        client,
        chat_model,
        clock,
        scheduler,
        seeded_settings,
        "work was long today",
        [],
        operations=[
            {"action": "add", "category": "Life details", "content": "A nurse"}
        ],
    )
    end_conversation(
        client, chat_model, clock, scheduler, seeded_settings, "still tired", []
    )

    [gap] = gaps(engine)
    assert gap["question"] == RELATIONSHIPS_GAP
    assert gap["state"] == "waiting"
    assert (gap["not_before"], gap["not_after"]) == (None, None)


def test_the_reply_plan_sees_open_curiosities_with_the_gap_rule_and_no_agenda(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    clock: FakeClock,
    scheduler: FakeScheduler,
    seeded_settings: dict[str, Any],
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)
    end_conversation(
        client, chat_model, clock, scheduler, seeded_settings, "long day", []
    )

    saw = without_times(reply_plan_sees(client, chat_model, "my sister called"))

    assert "Their open Curiosities: things you've been wondering about them" in saw
    assert f"[1] {LIFE_DETAILS_GAP}" in saw
    assert "Ask it only when their own latest message opens this topic" in saw
    assert "Agenda" not in saw
    assert "Familiarity" not in saw
    assert "Pattern" not in saw


def test_a_fill_a_gap_curiosity_is_never_sent_as_a_check_in(
    client: TestClient,
    engine: Engine,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    clock: FakeClock,
    scheduler: FakeScheduler,
    seeded_settings: dict[str, Any],
) -> None:
    set_up_user_with_due_curiosities(
        client,
        auth_verifier,
        chat_channel,
        chat_model,
        clock,
        scheduler,
        seeded_settings,
        [],
    )
    [gap] = gaps(engine)
    chat_model.script(json.dumps({"kind": "A casual hello", "message": "hey you!"}))

    scheduler.tick()

    saw = check_in_model_saw(chat_model)
    assert WONDERING_OFFERED not in saw
    assert gap["question"] not in saw
    with engine.connect() as connection:
        state = connection.execute(
            text("SELECT state FROM curiosities WHERE id = :id"), {"id": gap["id"]}
        ).scalar_one()
    assert state == "waiting"
