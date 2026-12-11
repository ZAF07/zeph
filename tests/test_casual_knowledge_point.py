import json
import shutil
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient
from sqlalchemy import Engine

from companion.adapters.postgres.approved_knowledge import load_approved_knowledge
from companion.adapters.postgres.knowledge_base import PostgresKnowledgeBaseRepository
from companion.core.models import KnowledgeEntry
from companion.main import APPROVED_KNOWLEDGE_DIR
from tests.fakes import (
    ChatModelCall,
    FakeAuthVerifier,
    FakeChatChannel,
    FakeEmbedder,
    ScriptedChatModel,
    casual_planner_answer,
    understanding_answer,
)
from tests.telegram_helpers import (
    connect_telegram,
    send_to_webhook,
    telegram_text_update,
)

SHOULD_STATEMENTS = "should-statements"
FRIENDS_MESSAGE = "friends should ask about my life, so they're not real friends"
POINT = (
    "Ask whether 'friends should ask' feels like a rule to them, so it hurts "
    "more when it's broken. Don't call it a flaw."
)
NAMING_POINT = "Tell them this sounds like Should statements, a known habit."


def publish_should_statements(
    engine: Engine, embedder: FakeEmbedder, folder: Path
) -> KnowledgeEntry:
    """Publish the real "Should" statements item, as the app's seed has it."""
    (folder / "items").mkdir()
    shutil.copy(APPROVED_KNOWLEDGE_DIR / "frameworks.json", folder)
    shutil.copy(
        APPROVED_KNOWLEDGE_DIR / "items" / f"{SHOULD_STATEMENTS}.json",
        folder / "items",
    )
    load_approved_knowledge(engine, folder, embedder)
    [entry] = PostgresKnowledgeBaseRepository(engine).matching_words(
        "should statements", limit=1
    )
    return entry


def send_with_plan(
    client: TestClient,
    chat_model: ScriptedChatModel,
    distress: str = "none",
    **plan: Any,
) -> tuple[ChatModelCall, ChatModelCall]:
    """Send the friends message with the Casual Plan answering `plan`.

    Returns:
        The Casual Planner call and the reply call.
    """
    chat_model.calls.clear()
    chat_model.casual_planner_calls.clear()
    chat_model.script_understanding(
        understanding_answer(
            distress=distress,
            means="They hold friends to a rule that friends should ask.",
        )
    )
    chat_model.script_casual_planner(casual_planner_answer(**plan))
    chat_model.script("does 'friends should ask' feel like a rule for you?")
    assert send_to_webhook(client, telegram_text_update(FRIENDS_MESSAGE)) == 200
    [reply_call] = chat_model.calls
    return chat_model.casual_planner_calls[-1], reply_call


def test_the_planner_thinks_with_the_full_item_and_the_reply_only_gets_its_point(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    embedder: FakeEmbedder,
    engine: Engine,
    tmp_path: Path,
) -> None:
    entry = publish_should_statements(engine, embedder, tmp_path)
    connect_telegram(client, auth_verifier, chat_channel)

    planner_call, reply_call = send_with_plan(
        client, chat_model, knowledge=[1], knowledge_point=POINT
    )

    shown = planner_call.history[0].text
    assert f"[1] {entry.name} ({entry.type.value}, knowledge version " in shown
    assert f"When it fits: {entry.applicability[0]}" in shown
    assert f"How it works: {entry.mechanism}" in shown
    assert f"When it doesn't fit: {entry.limitations[0]}" in shown
    assert f"[1.1] {entry.claims[0].statement}" in shown
    reply = reply_call.instructions
    assert POINT in reply
    assert "without changing what it says" in reply
    assert f"- {entry.limitations[0]}" in reply
    assert entry.definition not in reply
    assert entry.mechanism is not None and entry.mechanism not in reply
    assert entry.claims[0].statement not in reply
    assert "Knowledge passages" not in reply
    guidance = reply.split("## 3. Today's guidance")[1].split("## 4.")[0]
    assert POINT in guidance


def test_the_picked_version_and_the_point_are_kept_on_the_casual_plan(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    embedder: FakeEmbedder,
    engine: Engine,
    tmp_path: Path,
) -> None:
    entry = publish_should_statements(engine, embedder, tmp_path)
    connect_telegram(client, auth_verifier, chat_channel)

    send_with_plan(client, chat_model, knowledge=[1], knowledge_point=POINT)
    follow_up_call, _ = send_with_plan(client, chat_model)

    with engine.connect() as connection:
        [stored] = connection.exec_driver_sql(
            "SELECT form -> 'knowledge' FROM casual_plans "
            "WHERE form -> 'knowledge' IS NOT NULL AND form ->> 'knowledge' != 'null'"
        ).scalars()
    knowledge = stored if isinstance(stored, dict) else json.loads(stored)
    assert knowledge["entries"] == [
        {"version_id": str(entry.version_id), "name": entry.name}
    ]
    assert knowledge["point"] == POINT
    assert f"Knowledge point ({entry.name}): {POINT}" in (
        follow_up_call.history[0].text
    )


def test_when_they_ask_where_it_comes_from_the_reply_gets_the_claim_and_source(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    embedder: FakeEmbedder,
    engine: Engine,
    tmp_path: Path,
) -> None:
    entry = publish_should_statements(engine, embedder, tmp_path)
    connect_telegram(client, auth_verifier, chat_channel)

    _, reply_call = send_with_plan(
        client,
        chat_model,
        knowledge=[1],
        knowledge_point="Explain where the idea comes from, plainly.",
        point_names_idea=True,
        knowledge_claims=["1.3"],
    )

    reply = reply_call.instructions
    claim = entry.claims[2]
    how_sure = claim.epistemic_status.replace("_", " ")
    assert f"- {claim.statement} (how sure: {how_sure}). Sources: " in reply
    assert entry.sources[0] in reply
    assert entry.claims[0].statement not in reply


def test_a_point_naming_an_idea_reaches_the_reply_while_they_are_only_hurting(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    embedder: FakeEmbedder,
    engine: Engine,
    tmp_path: Path,
) -> None:
    publish_should_statements(engine, embedder, tmp_path)
    connect_telegram(client, auth_verifier, chat_channel)

    _, naming = send_with_plan(
        client,
        chat_model,
        distress="hurting",
        knowledge=[1],
        knowledge_point=NAMING_POINT,
    )

    assert NAMING_POINT in naming.instructions


def test_a_point_naming_an_idea_never_reaches_the_reply_while_overwhelmed(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    embedder: FakeEmbedder,
    engine: Engine,
    tmp_path: Path,
) -> None:
    entry = publish_should_statements(engine, embedder, tmp_path)
    connect_telegram(client, auth_verifier, chat_channel)

    _, naming = send_with_plan(
        client,
        chat_model,
        distress="overwhelmed",
        knowledge=[1],
        knowledge_point=NAMING_POINT,
    )
    _, shaping = send_with_plan(
        client, chat_model, distress="overwhelmed", knowledge=[1], knowledge_point=POINT
    )

    assert NAMING_POINT not in naming.instructions
    assert f"- {entry.limitations[0]}" not in naming.instructions
    assert POINT in shaping.instructions
