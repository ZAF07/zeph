import json
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy import Engine, text

from companion.core.curiosities import (
    area_with_most_missing,
    plan_life_map_curiosity,
)
from companion.core.life_map import (
    DEFAULT_LIFE_AREAS,
    LIFE_AREA_CHECKLISTS,
    life_area_details,
    plan_life_map,
    read_life_areas,
    whole_life_map,
)
from companion.core.models import (
    Curiosity,
    CuriosityAim,
    CuriositySensitivity,
    CuriosityState,
    LifeArea,
    LifeAreaDetails,
    LifeMapArea,
    ThreadReaction,
)
from tests.fakes import (
    FakeAuthVerifier,
    FakeChatChannel,
    FakeClock,
    FakeScheduler,
    ScriptedChatModel,
    without_times,
)
from tests.telegram_helpers import auth_headers, connect_telegram, owner_headers
from tests.test_check_in_sending import set_up_user_with_check_ins
from tests.test_curiosities import casual_planner_sees, end_conversation
from tests.test_curiosity_check_in import WONDERING_OFFERED, check_in_model_saw

NOW = datetime(2026, 12, 5, 9, 0, tzinfo=UTC)
USER_ID = uuid4()
AREAS = list(DEFAULT_LIFE_AREAS.values())
WORK_QUESTION = (
    "What would they tell you about this part of their life: Work and career?"
)
WORK_OPERATION = {
    "action": "add",
    "category": "Life details",
    "content": "Works as a nurse on a night ward",
    "areas": ["work"],
}
PARTNER_QUESTION = "What would they tell you about this part of their life: Partner?"
PARTNER_GOAL = "; ".join(LIFE_AREA_CHECKLISTS[LifeArea.PARTNER])
SISTER_THREAD = {
    "title": "Falling-out with Mei",
    "story": "On 5 Dec 2026 they said their sister Mei stopped replying.",
    "people": ["Mei", "sister"],
    "open": True,
    "areas": ["family"],
}
LIFE_MAP_ANSWER = json.dumps(
    {
        "areas": [
            {
                "area": "work",
                "known": "They are a nurse on a night ward.",
                "missing": [2, 3, 4],
            },
            {
                "area": "family",
                "known": "Their sister Mei has stopped replying to them.",
                "missing": [1, 3],
            },
            {"area": "health", "known": "Made up.", "missing": [1]},
        ]
    }
)


def entry(area: LifeArea, missing: int) -> LifeMapArea:
    """Make a Life Map entry missing the first points of its area's checklist."""
    return LifeMapArea(
        user_id=USER_ID,
        area=area,
        known="Something known.",
        missing=LIFE_AREA_CHECKLISTS[area][:missing],
        updated_at=NOW,
    )


def life_map_curiosity_about(
    area: LifeArea, state: CuriosityState, goal: str = ""
) -> Curiosity:
    """Make one of the User's Life Map Curiosities."""
    return Curiosity(
        id=uuid4(),
        user_id=USER_ID,
        question="?",
        why="",
        not_before=None,
        sensitivity=CuriositySensitivity.LOW,
        state=state,
        created_at=NOW,
        aim=CuriosityAim.LIFE_MAP,
        goal=goal,
        life_area=area,
    )


def rows(engine: Engine, query: str) -> list[dict[str, Any]]:
    """Read rows from the database."""
    with engine.connect() as connection:
        return [dict(row) for row in connection.execute(text(query)).mappings()]


def life_map_rows(engine: Engine) -> dict[str, dict[str, Any]]:
    """Read every saved Life Map entry, by area."""
    return {row["area"]: row for row in rows(engine, "SELECT * FROM life_map_areas")}


def end_work_and_sister_conversation(
    client: TestClient,
    chat_model: ScriptedChatModel,
    clock: FakeClock,
    scheduler: FakeScheduler,
    seeded_settings: dict[str, Any],
) -> None:
    """End a Conversation about work and a sister, tagged work and family."""
    chat_model.script_life_map(LIFE_MAP_ANSWER)
    end_conversation(
        client,
        chat_model,
        clock,
        scheduler,
        seeded_settings,
        "night shift again, and my sister Mei still won't reply",
        [],
        operations=[WORK_OPERATION],
        threads=[SISTER_THREAD],
    )


def test_every_life_area_has_a_checklist_of_three_to_six_points() -> None:
    assert set(LIFE_AREA_CHECKLISTS) == set(LifeArea) == set(DEFAULT_LIFE_AREAS)
    assert all(3 <= len(points) <= 6 for points in LIFE_AREA_CHECKLISTS.values())


def test_an_admins_wording_replaces_the_one_fixed_in_code_for_that_area_only() -> None:
    edited = LifeAreaDetails(LifeArea.WORK, "Work", "Their job.")

    details = life_area_details([edited])

    assert [each.area for each in details] == list(LifeArea)
    assert details[0] == edited
    assert details[1] == DEFAULT_LIFE_AREAS[LifeArea.FAMILY]


def test_area_tags_keep_only_life_areas_each_once_in_the_fixed_order() -> None:
    assert read_life_areas(["family", " Work ", "work", "pets", 3]) == (
        LifeArea.WORK,
        LifeArea.FAMILY,
    )
    assert read_life_areas("work") is None
    assert read_life_areas(None) is None


def test_the_life_map_keeps_only_touched_areas_with_points_from_their_checklist() -> (
    None
):
    entries = [
        {"area": "work", "known": " Nurse. ", "missing": [4, 2, 2, 9, "3", True]},
        {"area": "work", "known": "Again.", "missing": []},
        {"area": "family", "known": "", "missing": [1]},
        {"area": "health", "known": "Not touched.", "missing": [1]},
        "not an entry",
    ]

    planned = plan_life_map(entries, [LifeArea.WORK, LifeArea.FAMILY], USER_ID, NOW)

    work = LIFE_AREA_CHECKLISTS[LifeArea.WORK]
    assert planned == [
        LifeMapArea(USER_ID, LifeArea.WORK, "Nurse.", (work[1], work[3]), NOW)
    ]


def test_the_area_with_the_most_missing_points_is_picked_first_in_order_on_a_tie() -> (
    None
):
    life_map = [
        entry(LifeArea.FAMILY, 3),
        entry(LifeArea.WORK, 3),
        entry(LifeArea.HEALTH, 1),
    ]

    assert area_with_most_missing(life_map, []) == life_map[1]
    assert area_with_most_missing([entry(LifeArea.WORK, 0)], []) is None


def test_an_area_they_never_talked_about_misses_its_whole_checklist() -> None:
    work = entry(LifeArea.WORK, 1)

    life_map = whole_life_map([work], USER_ID, NOW)

    assert [each.area for each in life_map] == list(LifeArea)
    assert life_map[0] == work
    assert life_map[1] == LifeMapArea(
        USER_ID, LifeArea.FAMILY, "", LIFE_AREA_CHECKLISTS[LifeArea.FAMILY], NOW
    )
    assert area_with_most_missing(life_map, []) == life_map[1]


def test_an_area_they_asked_to_drop_is_never_picked_again() -> None:
    life_map = [entry(LifeArea.WORK, 3), entry(LifeArea.FAMILY, 2)]
    dropped = [
        replace(
            life_map_curiosity_about(LifeArea.WORK, CuriosityState.RAISED),
            reaction=ThreadReaction.ASKED_TO_DROP,
        )
    ]

    assert area_with_most_missing(life_map, dropped) == life_map[1]


def test_a_new_life_map_curiosity_names_its_area_and_its_missing_points() -> None:
    changes = plan_life_map_curiosity([entry(LifeArea.WORK, 2)], AREAS, [], [], NOW)

    [curiosity] = changes.added
    work = LIFE_AREA_CHECKLISTS[LifeArea.WORK]
    assert curiosity.aim == CuriosityAim.LIFE_MAP
    assert curiosity.life_area == LifeArea.WORK
    assert curiosity.question == WORK_QUESTION
    assert curiosity.goal == f"{work[0]}; {work[1]}"
    assert curiosity.state == CuriosityState.WAITING
    assert (curiosity.not_before, curiosity.not_after) == (None, None)


def test_only_one_life_map_curiosity_waits_and_its_goal_follows_the_life_map() -> None:
    work = LIFE_AREA_CHECKLISTS[LifeArea.WORK]
    waiting = life_map_curiosity_about(
        LifeArea.WORK, CuriosityState.WAITING, f"{work[0]}; {work[1]}"
    )
    life_map = [entry(LifeArea.WORK, 2), entry(LifeArea.FAMILY, 4)]

    unchanged = plan_life_map_curiosity(life_map, AREAS, [waiting], [], NOW)
    narrowed = plan_life_map_curiosity(
        [entry(LifeArea.WORK, 1)], AREAS, [waiting], [], NOW
    )

    assert (unchanged.added, unchanged.updated) == ([], [])
    assert narrowed.added == []
    assert narrowed.updated == [replace(waiting, goal=work[0])]


def test_a_waiting_life_map_curiosity_is_closed_once_its_area_misses_nothing() -> None:
    waiting = life_map_curiosity_about(LifeArea.WORK, CuriosityState.WAITING, "x")

    learned = plan_life_map_curiosity(
        [entry(LifeArea.WORK, 0)], AREAS, [waiting], [], NOW
    )
    deleted = plan_life_map_curiosity([], AREAS, [waiting], [], NOW)

    closed = [replace(waiting, state=CuriosityState.CLOSED)]
    assert learned.updated == closed
    assert deleted.updated == closed


def test_a_life_map_curiosity_is_never_due_for_a_check_in(
    client: TestClient,
    engine: Engine,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    clock: FakeClock,
    scheduler: FakeScheduler,
    seeded_settings: dict[str, Any],
) -> None:
    set_up_user_with_check_ins(client, auth_verifier, chat_channel)
    end_work_and_sister_conversation(
        client, chat_model, clock, scheduler, seeded_settings
    )
    clock.advance(timedelta(days=2))
    chat_channel.sent.clear()
    [curiosity] = rows(engine, "SELECT * FROM curiosities WHERE aim = 'life_map'")
    chat_model.script(json.dumps({"kind": "A casual hello", "message": "hey you!"}))

    scheduler.tick()

    saw = check_in_model_saw(chat_model)
    assert WONDERING_OFFERED not in saw
    assert curiosity["question"] not in saw
    [after] = rows(engine, "SELECT * FROM curiosities WHERE aim = 'life_map'")
    assert after["state"] == "waiting"


def test_a_conversation_about_work_and_a_sister_tags_and_writes_those_two_areas(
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

    end_work_and_sister_conversation(
        client, chat_model, clock, scheduler, seeded_settings
    )

    [item] = rows(
        engine, "SELECT * FROM memory_items WHERE content LIKE 'Works as a nurse%'"
    )
    [thread] = rows(engine, "SELECT * FROM life_threads")
    assert item["life_areas"] == ["work"]
    assert thread["life_areas"] == ["family"]
    [call] = chat_model.life_map_calls
    saw = call.history[0].text
    assert "[work] Work and career:" in saw
    assert "[family] Family:" in saw
    assert "- Works as a nurse on a night ward" in saw
    assert "- Falling-out with Mei: On 5 Dec 2026" in saw
    assert "my sister Mei still won't reply" in saw
    for untouched in set(LifeArea) - {LifeArea.WORK, LifeArea.FAMILY}:
        assert f"[{untouched.value}]" not in saw
    work, family = (
        LIFE_AREA_CHECKLISTS[LifeArea.WORK],
        LIFE_AREA_CHECKLISTS[LifeArea.FAMILY],
    )
    life_map = life_map_rows(engine)
    assert set(life_map) == {"work", "family"}
    assert life_map["work"]["known"] == "They are a nurse on a night ward."
    assert life_map["work"]["missing"] == [work[1], work[2], work[3]]
    assert life_map["family"]["missing"] == [family[0], family[2]]
    assert chat_model.call_order.index("life_map") == (
        chat_model.call_order.index("thread_keeping") + 1
    )


def test_the_steps_that_save_memory_are_shown_the_life_areas_to_tag_with(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    clock: FakeClock,
    scheduler: FakeScheduler,
    seeded_settings: dict[str, Any],
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)
    headers = owner_headers(client, auth_verifier)
    client.put(
        "/api/admin/life-areas/money",
        headers=headers,
        json={"name": "Money matters", "description": "Income and debts."},
    )

    end_conversation(
        client, chat_model, clock, scheduler, seeded_settings, "long day", []
    )

    for call in (chat_model.processing_calls[-1], chat_model.thread_keeping_calls[-1]):
        saw = call.history[0].text
        assert "- work (Work and career): Their job or studies" in saw
        assert "- money (Money matters): Income and debts." in saw


def test_a_conversation_that_touches_no_life_area_makes_no_life_map_call(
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
        "long day",
        [],
        operations=[
            {"action": "add", "category": "Life details", "content": "Likes tea"}
        ],
    )

    assert chat_model.life_map_calls == []
    assert life_map_rows(engine) == {}
    [curiosity] = rows(engine, "SELECT * FROM curiosities")
    assert curiosity["life_area"] == "work"
    assert curiosity["goal"] == "; ".join(LIFE_AREA_CHECKLISTS[LifeArea.WORK])


def test_a_conversation_end_writes_one_life_map_curiosity_for_the_biggest_gap(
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

    end_work_and_sister_conversation(
        client, chat_model, clock, scheduler, seeded_settings
    )
    end_conversation(
        client, chat_model, clock, scheduler, seeded_settings, "still tired", []
    )

    [curiosity] = rows(engine, "SELECT * FROM curiosities")
    assert curiosity["aim"] == "life_map"
    assert curiosity["life_area"] == "partner"
    assert curiosity["question"] == PARTNER_QUESTION
    assert curiosity["goal"] == PARTNER_GOAL
    assert curiosity["state"] == "waiting"
    assert (curiosity["not_before"], curiosity["not_after"]) == (None, None)


def test_the_casual_planner_may_ask_a_life_map_curiosity_at_an_opening_or_a_calm_pause(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    clock: FakeClock,
    scheduler: FakeScheduler,
    seeded_settings: dict[str, Any],
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)
    end_work_and_sister_conversation(
        client, chat_model, clock, scheduler, seeded_settings
    )

    saw = without_times(casual_planner_sees(client, chat_model, "work was odd today"))

    assert f"[1] {PARTNER_QUESTION}" in saw
    assert (
        "Ask it when their own latest message opens this topic, or at a calm, "
        "natural pause in the chat; never mid-story" in saw
    )
    assert f"What Zeph wants to learn: {PARTNER_GOAL}" in saw
    assert "A Life Map Curiosity is about a part of their life" in (
        chat_model.casual_planner_calls[-1].instructions
    )


def test_the_dashboard_shows_the_life_map_and_a_user_can_delete_an_area(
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
    headers = auth_headers(auth_verifier, "user_maya")
    end_work_and_sister_conversation(
        client, chat_model, clock, scheduler, seeded_settings
    )

    areas = client.get("/api/life-map", headers=headers).json()["areas"]

    assert [area["area"] for area in areas] == [area.value for area in LifeArea]
    assert areas[0]["name"] == "Work and career"
    assert areas[0]["known"] == "They are a nurse on a night ward."
    assert areas[0]["updated_at"] is not None
    assert (areas[2]["known"], areas[2]["updated_at"]) == (None, None)
    assert "missing" not in areas[0]

    assert client.delete("/api/life-map/work", headers=headers).status_code == 204
    assert client.delete("/api/life-map/work", headers=headers).status_code == 404
    assert client.delete("/api/life-map/pets", headers=headers).status_code == 422
    assert set(life_map_rows(engine)) == {"family"}
    assert client.get("/api/life-map").status_code == 401


def test_deleting_a_memory_item_or_life_thread_deletes_its_areas_summaries(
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
    headers = auth_headers(auth_verifier, "user_maya")
    end_work_and_sister_conversation(
        client, chat_model, clock, scheduler, seeded_settings
    )
    [item] = rows(
        engine, "SELECT id FROM memory_items WHERE content LIKE 'Works as a nurse%'"
    )
    [thread] = rows(engine, "SELECT id FROM life_threads")

    client.delete(f"/api/memory-items/{item['id']}", headers=headers)
    assert set(life_map_rows(engine)) == {"family"}

    client.delete(f"/api/life-threads/{thread['id']}", headers=headers)
    assert life_map_rows(engine) == {}


def test_delete_my_data_clears_the_life_map(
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
    headers = auth_headers(auth_verifier, "user_maya")
    end_work_and_sister_conversation(
        client, chat_model, clock, scheduler, seeded_settings
    )
    assert set(life_map_rows(engine)) == {"work", "family"}

    assert client.delete("/api/me/data", headers=headers).status_code == 204

    assert life_map_rows(engine) == {}


def test_deleting_an_account_removes_the_life_map(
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
    headers = auth_headers(auth_verifier, "user_maya")
    end_work_and_sister_conversation(
        client, chat_model, clock, scheduler, seeded_settings
    )

    assert client.delete("/api/me", headers=headers).status_code == 204

    assert life_map_rows(engine) == {}


def test_an_admin_edits_a_life_areas_name_and_description_but_not_its_checklist(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
) -> None:
    headers = owner_headers(client, auth_verifier)

    saved = client.put(
        "/api/admin/life-areas/work",
        headers=headers,
        json={"name": " Work ", "description": "Their job."},
    )
    areas = client.get("/api/admin/life-areas", headers=headers).json()["areas"]

    assert saved.status_code == 200
    assert saved.json()["name"] == "Work"
    assert [area["area"] for area in areas] == [area.value for area in LifeArea]
    assert (areas[0]["name"], areas[0]["description"]) == ("Work", "Their job.")
    assert areas[0]["checklist"] == list(LIFE_AREA_CHECKLISTS[LifeArea.WORK])
    assert areas[1]["name"] == "Family"
    blank = client.put(
        "/api/admin/life-areas/work",
        headers=headers,
        json={"name": " ", "description": "Their job."},
    )
    assert blank.status_code == 422
    not_admin = client.get(
        "/api/admin/life-areas", headers=auth_headers(auth_verifier, "user_maya")
    )
    assert not_admin.status_code == 403


def test_an_answer_with_no_list_of_missing_points_is_not_read_as_nothing_missing() -> (
    None
):
    entries = [
        {"area": "work", "known": "Nurse."},
        {"area": "family", "known": "A sister.", "missing": "none"},
    ]

    assert plan_life_map(entries, [LifeArea.WORK, LifeArea.FAMILY], USER_ID, NOW) == []


def test_a_memory_item_removed_in_chat_has_its_area_written_again_from_nothing(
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
    end_work_and_sister_conversation(
        client, chat_model, clock, scheduler, seeded_settings
    )
    headers = auth_headers(auth_verifier, "user_maya")
    groups = client.get("/api/memory-items", headers=headers).json()["groups"]
    contents = [item["content"] for group in groups for item in group["items"]]
    number = contents.index(WORK_OPERATION["content"]) + 1

    end_conversation(
        client,
        chat_model,
        clock,
        scheduler,
        seeded_settings,
        "please forget what I said about my job",
        [],
        operations=[{"action": "remove", "item": number}],
    )

    saw = chat_model.life_map_calls[-1].history[0].text
    assert "[work] Work and career:" in saw
    assert "[family]" not in saw
    assert "Known so far: Nothing yet." in saw
    assert "They are a nurse on a night ward." not in saw
    assert set(life_map_rows(engine)) == {"family"}


def test_an_area_they_asked_to_drop_gets_no_new_life_map_curiosity(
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
    end_work_and_sister_conversation(
        client, chat_model, clock, scheduler, seeded_settings
    )
    with engine.begin() as connection:
        connection.execute(
            text(
                "UPDATE curiosities SET state = 'raised', raised_at = now(), "
                "reaction = 'asked_to_drop' WHERE life_area = 'partner'"
            )
        )

    end_conversation(
        client, chat_model, clock, scheduler, seeded_settings, "long day", []
    )

    [waiting] = rows(
        engine,
        "SELECT * FROM curiosities WHERE aim = 'life_map' AND state = 'waiting'",
    )
    assert waiting["life_area"] == "friends"
