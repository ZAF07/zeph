from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient

from companion.adapters.openrouter.chat_model import OpenRouterChatModel
from tests.fakes import FakeAuthVerifier, FakeChatChannel
from tests.telegram_helpers import (
    TELEGRAM_CHAT_ID,
    connect_telegram,
    send_to_webhook,
    telegram_text_update,
)


@pytest.fixture
def openrouter_requests() -> list[httpx.Request]:
    """Every request the OpenRouter adapter sent."""
    return []


@pytest.fixture
def chat_model(openrouter_requests: list[httpx.Request]) -> OpenRouterChatModel:
    """The real OpenRouter adapter, talking to a server that is always down."""

    def always_unavailable(request: httpx.Request) -> httpx.Response:
        openrouter_requests.append(request)
        return httpx.Response(503)

    return OpenRouterChatModel(
        "sk-or-test",
        http_client=httpx.Client(transport=httpx.MockTransport(always_unavailable)),
        sleep=lambda seconds: None,
    )


def test_a_model_that_stays_down_is_tried_again_then_a_fallback_is_sent(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    seeded_settings: dict[str, Any],
    openrouter_requests: list[httpx.Request],
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)

    send_to_webhook(client, telegram_text_update("hi"))

    assert len(openrouter_requests) == 1 + seeded_settings["model_retry_count"]
    [sent] = chat_channel.texts_sent_to(TELEGRAM_CHAT_ID)
    assert sent in seeded_settings["reply_failed_messages"]
