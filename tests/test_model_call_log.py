import logging
from datetime import timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, text

from companion.adapters.postgres.repositories import build_postgres_repositories
from companion.core.model_call_log import ModelCallLog, ModelCallRequest
from companion.core.models import (
    ChatLine,
    ChatRole,
    ModelAnswer,
    ModelCallTraceDetails,
    ModelStep,
    WebSearchResult,
)
from companion.core.platform_settings import MODEL_RETRY_COUNT
from companion.core.usage import UsageLimiter, UsageRecordingChatModel
from tests.fakes import (
    FakeAuthVerifier,
    FakeChatChannel,
    FakeClock,
    FakePhotoViewer,
    FakeScheduler,
    FakeTimer,
    FakeWebSearch,
    ScriptedChatModel,
    ToolCall,
    casual_planner_answer,
    understanding_answer,
    without_times,
)
from tests.telegram_helpers import (
    OWNER_TELEGRAM_USER_ID,
    auth_headers,
    connect_owner_telegram,
    connect_telegram,
    owner_headers,
    post_to_webhook,
    send_to_webhook,
    telegram_photo_update,
    telegram_text_update,
)
from tests.test_check_in_sending import send_check_ins, set_up_user_with_check_ins
from tests.test_life_threads import MEI_STORY, start_mei_thread
from tests.test_post_conversation import have_conversation, processing_answer
from tests.test_reply_tools import add_user, snapshot_for

SECRET_WORDS = "my secret plan about the lighthouse"
SEARCH_RESULT = WebSearchResult(
    title="Lighthouses", url="https://example.com/lighthouses", content="Tall."
)


def list_traces(
    client: TestClient, headers: dict[str, str], **filters: Any
) -> list[dict[str, Any]]:
    """List Model Call Log traces through the Admin API."""
    response = client.get("/api/admin/model-calls", params=filters, headers=headers)
    assert response.status_code == 200
    traces: list[dict[str, Any]] = response.json()["traces"]
    return traces


def open_trace(
    client: TestClient, headers: dict[str, str], trace_id: str
) -> dict[str, Any]:
    """Open one Model Call Log trace through the Admin API."""
    response = client.get(f"/api/admin/model-calls/{trace_id}", headers=headers)
    assert response.status_code == 200
    trace: dict[str, Any] = response.json()
    return trace


def stored_model_calls(engine: Engine) -> list[str]:
    """Read every stored Model Call Log row as text, every column included."""
    with engine.connect() as connection:
        return list(
            connection.execute(text("SELECT model_calls::text FROM model_calls"))
            .scalars()
            .all()
        )


def test_a_plain_users_message_makes_a_trace_with_no_content(
    client: TestClient,
    engine: Engine,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    web_search: FakeWebSearch,
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)
    web_search.results = [SEARCH_RESULT]
    chat_model.script(
        ToolCall("web_search", {"query": "lighthouse"}), "that sounds lovely"
    )

    send_to_webhook(client, telegram_text_update(SECRET_WORDS))

    admin = owner_headers(client, auth_verifier)
    [trace] = list_traces(client, admin)
    assert trace["kind"] == "message"
    assert trace["has_content"] is False
    opened = open_trace(client, admin, trace["trace_id"])
    steps = [call["step"] for call in opened["calls"]]
    assert steps == [
        "safeguard",
        "understanding",
        "casual_planner",
        "reply",
        "settings_claim_check",
    ]
    assert [call["thinking"] for call in opened["calls"]] == [
        True,
        True,
        True,
        False,
        False,
    ]
    reply = opened["calls"][-2]
    assert reply["model"]
    assert reply["tokens_in"] > 0
    assert reply["tokens_out"] > 0
    assert reply["duration_ms"] >= 0
    assert reply["error"] is None
    assert reply["tools_called"] == ["web_search"]
    assert reply["understanding_shape"] is None
    assert all(call["content"] is None for call in opened["calls"])
    assert "lighthouse" not in str(opened)
    stored = stored_model_calls(engine)
    assert len(stored) == 5
    assert not any("lighthouse" in row for row in stored)


def test_an_admins_own_message_keeps_full_content_with_tool_calls(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    web_search: FakeWebSearch,
) -> None:
    admin = connect_owner_telegram(client, auth_verifier, chat_channel)
    web_search.results = [SEARCH_RESULT]
    chat_model.script(
        ToolCall("web_search", {"query": "lighthouse"}), "that sounds lovely"
    )

    send_to_webhook(client, telegram_text_update(SECRET_WORDS, OWNER_TELEGRAM_USER_ID))

    [trace] = list_traces(client, admin)
    assert trace["has_content"] is True
    reply = open_trace(client, admin, trace["trace_id"])["calls"][-2]
    content = reply["content"]
    assert content["instructions"]
    newest = content["history"][-1]
    assert newest["role"] == "user"
    assert without_times(newest["text"]) == SECRET_WORDS
    assert "web_search" in [tool["name"] for tool in content["tools_offered"]]
    [tool_call] = content["tool_calls"]
    assert tool_call["name"] == "web_search"
    assert tool_call["arguments"] == {"query": "lighthouse"}
    assert "Lighthouses" in tool_call["result"]
    assert content["response"] == "that sounds lovely"


def newest_call(
    client: TestClient, headers: dict[str, str], step: str
) -> dict[str, Any]:
    """Open the newest Message trace and return its call for one step."""
    newest = next(
        trace for trace in list_traces(client, headers) if trace["kind"] == "message"
    )
    calls = open_trace(client, headers, newest["trace_id"])["calls"]
    return next(call for call in calls if call["step"] == step)


def test_a_plain_users_understanding_and_casual_planner_show_shapes_and_never_words(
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
    start_mei_thread(client, chat_model, clock, scheduler, seeded_settings)
    clock.advance(timedelta(days=30))
    chat_model.script_understanding(
        understanding_answer(
            mood="furious",
            intensity="high",
            cause_known=False,
            distress="overwhelmed",
            means="They are fuming about the lighthouse.",
            look_up_past=["sister wedding", "mum's care"],
        )
    )
    chat_model.script_casual_planner(
        casual_planner_answer(
            need="Be heard",
            guidance="Let them rage about the lighthouse.",
            bring_up=[{"thread": 1, "how": "lead"}],
            threads_touched=[1],
            lead_move="Calm",
            support_move="Mirror",
            next_move="Reframe",
            next_move_why="once the anger has eased",
        )
    )
    chat_model.script("oh no, tell me more")

    send_to_webhook(client, telegram_text_update("Mei's wedding is next week"))

    admin = owner_headers(client, auth_verifier)
    understanding = newest_call(client, admin, "understanding")
    casual_plan = newest_call(client, admin, "casual_planner")
    assert understanding["content"] is None
    assert casual_plan["content"] is None
    assert understanding["understanding_shape"] == {
        "intensity": "high",
        "cause_known": False,
        "distress": "overwhelmed",
        "past_look_ups": 2,
    }
    assert understanding["casual_plan_shape"] is None
    assert casual_plan["casual_plan_shape"] == {
        "need": "Be heard",
        "lead_move": "Calm",
        "support_move": "Mirror",
        "next_move": "Reframe",
        "threads_reminded": 1,
        "threads_led_with": 1,
        "threads_woven_in": 0,
        "threads_left_alone": 0,
        "threads_held_back": 0,
        "read_formed": False,
        "read_said": False,
        "check_in_kinds_offered": 0,
        "check_in_kind": None,
        "curiosities_offered": 0,
        "curiosity_asked": False,
        "learning_aim": None,
        "opening": "overwhelmed",
        "lead": None,
        "lead_held_back_without_reason": False,
        "promised_topic": None,
    }
    assert casual_plan["understanding_shape"] is None
    for words in (
        "furious",
        "lighthouse",
        "anger has eased",
        "Falling-out with Mei",
        MEI_STORY,
    ):
        assert words not in str(understanding)
        assert words not in str(casual_plan)
        assert not any(words in row for row in stored_model_calls(engine))


def test_a_held_back_thread_shows_as_held_back_and_left_alone_when_chosen(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    clock: FakeClock,
    scheduler: FakeScheduler,
    seeded_settings: dict[str, Any],
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)
    start_mei_thread(client, chat_model, clock, scheduler, seeded_settings)
    clock.advance(timedelta(days=30))
    bring_up_mei = casual_planner_answer(bring_up=[{"thread": 1, "how": "weave"}])
    chat_model.script_casual_planner(
        bring_up_mei, bring_up_mei, casual_planner_answer()
    )
    chat_model.script("mm", "mm", "mm")

    send_to_webhook(client, telegram_text_update("Mei's wedding is next week"))
    admin = owner_headers(client, auth_verifier)
    first = newest_call(client, admin, "casual_planner")["casual_plan_shape"]
    send_to_webhook(client, telegram_text_update("Mei wants me there"))
    second = newest_call(client, admin, "casual_planner")["casual_plan_shape"]
    send_to_webhook(client, telegram_text_update("Mei is getting married"))
    third = newest_call(client, admin, "casual_planner")["casual_plan_shape"]

    assert (first["threads_woven_in"], first["threads_held_back"]) == (1, 0)
    assert second["threads_reminded"] == 1
    assert second["threads_held_back"] == 1
    assert second["threads_left_alone"] == 1
    assert second["threads_woven_in"] + second["threads_led_with"] == 0
    assert (third["threads_held_back"], third["threads_left_alone"]) == (1, 0)


def test_an_admins_own_understanding_and_casual_planner_show_shapes_with_content(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
) -> None:
    admin = connect_owner_telegram(client, auth_verifier, chat_channel)
    chat_model.script_understanding(understanding_answer(intensity="medium"))
    chat_model.script_casual_planner(casual_planner_answer(need="Be heard"))
    chat_model.script("that sounds lovely")

    send_to_webhook(client, telegram_text_update(SECRET_WORDS, OWNER_TELEGRAM_USER_ID))

    understanding = newest_call(client, admin, "understanding")
    casual_plan = newest_call(client, admin, "casual_planner")
    assert understanding["content"] is not None
    assert SECRET_WORDS in casual_plan["content"]["history"][0]["text"]
    shape = understanding["understanding_shape"]
    assert (shape["intensity"], shape["cause_known"]) == ("medium", True)
    assert casual_plan["casual_plan_shape"]["need"] == "Be heard"
    assert casual_plan["casual_plan_shape"]["threads_reminded"] == 0


def test_a_failed_understanding_shows_the_fallback_it_used(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)
    chat_model.script_understanding(RuntimeError("model is down"))
    chat_model.script("mm, tell me more")

    send_to_webhook(client, telegram_text_update(SECRET_WORDS))

    admin = owner_headers(client, auth_verifier)
    understanding = newest_call(client, admin, "understanding")
    assert understanding["error"] == "RuntimeError"
    assert understanding["understanding_shape"] == {
        "intensity": "low",
        "cause_known": True,
        "distress": "none",
        "past_look_ups": 0,
    }


def test_a_failed_casual_planner_shows_the_fallback_need_it_used(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)
    chat_model.script_casual_planner(RuntimeError("model is down"))
    chat_model.script("mm, tell me more")

    send_to_webhook(client, telegram_text_update(SECRET_WORDS))

    admin = owner_headers(client, auth_verifier)
    casual_plan = newest_call(client, admin, "casual_planner")
    assert casual_plan["error"] == "RuntimeError"
    shape = casual_plan["casual_plan_shape"]
    assert (shape["need"], shape["lead_move"], shape["support_move"]) == (
        "Ask more",
        None,
        None,
    )


def test_texts_sent_in_a_row_make_one_trace_for_their_message(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    timer: FakeTimer,
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)
    chat_model.script("oh no, what happened?")

    post_to_webhook(client, telegram_text_update("ugh"))
    post_to_webhook(client, telegram_text_update("bad day"))
    timer.end_message_waits()

    admin = owner_headers(client, auth_verifier)
    [trace] = list_traces(client, admin)
    assert trace["steps"] == [
        "safeguard",
        "safeguard",
        "understanding",
        "casual_planner",
        "reply",
        "settings_claim_check",
    ]


def test_a_failing_model_call_shows_its_error(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)
    chat_model.script(TimeoutError("the model took too long"))

    send_to_webhook(client, telegram_text_update(SECRET_WORDS))

    admin = owner_headers(client, auth_verifier)
    [trace] = list_traces(client, admin)
    assert trace["error_count"] == 1
    reply = open_trace(client, admin, trace["trace_id"])["calls"][-1]
    assert reply["step"] == "reply"
    assert reply["error"] == "TimeoutError"


def test_a_photo_is_part_of_its_messages_trace(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)
    chat_model.script("what a lovely desk")

    send_to_webhook(client, telegram_photo_update(caption="my new desk"))

    admin = owner_headers(client, auth_verifier)
    [trace] = list_traces(client, admin)
    assert "photo" in trace["steps"]


def test_check_ins_and_conversation_end_make_their_own_traces(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    clock: FakeClock,
    scheduler: FakeScheduler,
    seeded_settings: dict[str, Any],
) -> None:
    set_up_user_with_check_ins(client, auth_verifier, chat_channel)
    have_conversation(
        client,
        chat_model,
        clock,
        scheduler,
        seeded_settings,
        "I started a new job",
        processing_answer(summary="Started a new job."),
    )
    send_check_ins(chat_model, clock, scheduler, count=1)

    admin = owner_headers(client, auth_verifier)
    kinds = [trace["kind"] for trace in list_traces(client, admin)]
    assert sorted(kinds) == ["check_in", "conversation_end", "message"]
    [check_in] = list_traces(client, admin, step="check_in")
    assert check_in["steps"] == ["check_in"]
    [conversation_end] = list_traces(client, admin, step="conversation_end")
    assert conversation_end["kind"] == "conversation_end"


def test_traces_can_be_filtered_by_user_days_and_errors(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    clock: FakeClock,
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)
    admin = connect_owner_telegram(client, auth_verifier, chat_channel)
    chat_model.script("hello there")
    send_to_webhook(client, telegram_text_update("hi"))
    clock.advance(timedelta(days=3))
    chat_model.script("hi back", RuntimeError("down"))
    send_to_webhook(client, telegram_text_update("hey", OWNER_TELEGRAM_USER_ID))
    send_to_webhook(client, telegram_text_update("again", OWNER_TELEGRAM_USER_ID))

    maya_id = client.get(
        "/api/me", headers=auth_headers(auth_verifier, "user_maya")
    ).json()["id"]
    [maya_trace] = list_traces(client, admin, user_id=maya_id)
    assert maya_trace["user_id"] == maya_id
    assert len(list_traces(client, admin, days=1)) == 2
    [failed] = list_traces(client, admin, errors_only=True)
    assert failed["error_count"] == 1
    assert len(list_traces(client, admin)) == 3


def test_opening_a_trace_that_does_not_exist_is_not_found(
    client: TestClient, auth_verifier: FakeAuthVerifier
) -> None:
    admin = owner_headers(client, auth_verifier)

    response = client.get(
        "/api/admin/model-calls/00000000-0000-0000-0000-000000000000",
        headers=admin,
    )

    assert response.status_code == 404


def test_plain_users_cannot_see_the_model_call_log(
    client: TestClient, auth_verifier: FakeAuthVerifier
) -> None:
    response = client.get(
        "/api/admin/model-calls", headers=auth_headers(auth_verifier, "user_maya")
    )

    assert response.status_code == 403


def test_message_retention_removes_old_entries(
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
    have_conversation(
        client,
        chat_model,
        clock,
        scheduler,
        seeded_settings,
        "hi",
        processing_answer(summary="Said hi."),
    )
    assert stored_model_calls(engine)

    clock.advance(timedelta(days=seeded_settings["message_retention_days"] + 1))
    scheduler.tick()

    assert stored_model_calls(engine) == []


def record_one_call(
    engine: Engine,
    clock: FakeClock,
    content_for_everyone: bool,
    developer_logs: bool,
) -> ModelCallTraceDetails:
    """Record one plain User's model call straight into the Model Call Log."""
    repositories = build_postgres_repositories(engine)
    log = ModelCallLog(repositories, clock, content_for_everyone, developer_logs)
    snapshot = snapshot_for(add_user(repositories))
    log.record(
        snapshot,
        ModelCallRequest(
            step=ModelStep.REPLY,
            model="deepseek-flash",
            thinking=True,
            instructions="Be kind.",
            history=(ChatLine(ChatRole.USER, SECRET_WORDS),),
            tools=(),
        ),
        clock.now(),
        ModelAnswer(text="that sounds lovely", reasoning="They seem excited."),
    )
    return log.open_trace(snapshot.trace.id)


def test_the_log_keeps_the_two_instructions_as_the_one_text_the_model_reads(
    engine: Engine, clock: FakeClock
) -> None:
    repositories = build_postgres_repositories(engine)
    log = ModelCallLog(
        repositories, clock, content_for_everyone=True, developer_logs=False
    )
    scripted = ScriptedChatModel()
    scripted.script("hey")
    chat_model = UsageRecordingChatModel(
        scripted, FakePhotoViewer(), UsageLimiter(repositories, clock), log, clock
    )
    snapshot = snapshot_for(add_user(repositories))

    chat_model.generate(
        snapshot=snapshot,
        step=ModelStep.REPLY,
        model="deepseek-flash",
        thinking=False,
        instructions="Be kind.",
        history=[ChatLine(ChatRole.USER, "hi")],
        message_instructions="They just asked about work.",
    )

    [scripted_call] = scripted.calls
    assert scripted_call.fixed_instructions == "Be kind."
    assert scripted_call.message_instructions == "They just asked about work."
    [call] = log.open_trace(snapshot.trace.id).calls
    assert call.content is not None
    assert call.content.instructions == "Be kind.\n\nThey just asked about work."


def test_each_call_may_be_retried_as_often_as_the_platform_setting_says(
    engine: Engine, clock: FakeClock
) -> None:
    repositories = build_postgres_repositories(engine)
    log = ModelCallLog(
        repositories, clock, content_for_everyone=True, developer_logs=False
    )
    scripted = ScriptedChatModel()
    scripted.script("hey")
    chat_model = UsageRecordingChatModel(
        scripted, FakePhotoViewer(), UsageLimiter(repositories, clock), log, clock
    )
    snapshot = snapshot_for(add_user(repositories))

    chat_model.generate(
        snapshot=snapshot,
        step=ModelStep.REPLY,
        model="deepseek-flash",
        thinking=False,
        instructions="Be kind.",
        history=[ChatLine(ChatRole.USER, "hi")],
    )

    [scripted_call] = scripted.calls
    assert scripted_call.retry_count == snapshot.settings.get(MODEL_RETRY_COUNT) == 2


def test_an_eval_run_keeps_full_content_for_every_user(
    engine: Engine, clock: FakeClock
) -> None:
    trace = record_one_call(
        engine, clock, content_for_everyone=True, developer_logs=False
    )

    [call] = trace.calls
    assert call.content is not None
    assert call.content.history == (ChatLine(ChatRole.USER, SECRET_WORDS),)
    assert call.content.reasoning == "They seem excited."


def test_developer_logs_get_full_content_but_storage_does_not(
    engine: Engine, clock: FakeClock, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.INFO, logger="companion.core.model_call_log")

    trace = record_one_call(
        engine, clock, content_for_everyone=False, developer_logs=True
    )

    assert trace.calls[0].content is None
    assert SECRET_WORDS in caplog.text
    assert "They seem excited." in caplog.text


def test_without_developer_logs_nothing_is_logged(
    engine: Engine, clock: FakeClock, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.INFO, logger="companion.core.model_call_log")

    record_one_call(engine, clock, content_for_everyone=False, developer_logs=False)

    assert SECRET_WORDS not in caplog.text
