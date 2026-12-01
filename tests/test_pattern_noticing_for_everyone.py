from typing import Any

from fastapi.testclient import TestClient

from tests.fakes import (
    FakeAuthVerifier,
    FakeChatChannel,
    FakeClock,
    FakeScheduler,
    ScriptedChatModel,
)
from tests.telegram_helpers import (
    auth_headers,
    connect_telegram,
    onboarding_answers,
    owner_headers,
)
from tests.test_features import maya_id, switch_for_everyone
from tests.test_pattern_tagging import (
    end_tagged_conversation,
    observation_entry,
    observations_of,
)

MAYA = "user_maya"


def test_a_user_who_onboards_while_pattern_noticing_is_on_has_quotes_kept(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    clock: FakeClock,
    scheduler: FakeScheduler,
    seeded_settings: dict[str, Any],
) -> None:
    switch_for_everyone(
        client, owner_headers(client, auth_verifier), "pattern_noticing", True
    )
    headers = auth_headers(auth_verifier, MAYA)
    response = client.put("/api/onboarding", json=onboarding_answers(), headers=headers)
    assert response.status_code == 200
    connect_telegram(client, auth_verifier, chat_channel)

    end_tagged_conversation(
        client, chat_model, clock, scheduler, seeded_settings, observation_entry()
    )

    assert len(chat_model.pattern_tagging_calls) == 1
    assert len(observations_of(client.engine, maya_id(client, auth_verifier))) == 1


def test_an_existing_user_has_quotes_kept_once_pattern_noticing_is_switched_on(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    clock: FakeClock,
    scheduler: FakeScheduler,
    seeded_settings: dict[str, Any],
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)
    switch_for_everyone(
        client, owner_headers(client, auth_verifier), "pattern_noticing", True
    )

    end_tagged_conversation(
        client, chat_model, clock, scheduler, seeded_settings, observation_entry()
    )

    assert len(chat_model.pattern_tagging_calls) == 1
    assert len(observations_of(client.engine, maya_id(client, auth_verifier))) == 1


def test_there_is_no_pattern_noticing_notice_to_accept(
    client: TestClient, auth_verifier: FakeAuthVerifier
) -> None:
    headers = auth_headers(auth_verifier, MAYA)
    switch_for_everyone(
        client, owner_headers(client, auth_verifier), "pattern_noticing", True
    )

    me = client.get("/api/me", headers=headers).json()
    response = client.post("/api/me/pattern-noticing-told", headers=headers)

    assert "show_pattern_noticing_notice" not in me
    assert response.status_code in (404, 405)
