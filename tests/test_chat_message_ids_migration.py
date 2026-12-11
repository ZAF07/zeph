from fastapi.testclient import TestClient
from sqlalchemy import Engine, text

from tests.fakes import (
    FakeAuthVerifier,
    FakeChatChannel,
    ScriptedChatModel,
)
from tests.telegram_helpers import (
    connect_telegram,
    send_to_webhook,
    telegram_text_update,
)


def test_a_users_text_and_the_reply_keep_their_chat_message_ids(
    client: TestClient,
    engine: Engine,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)
    chat_model.script("oh no")

    send_to_webhook(client, telegram_text_update("rough day", message_id=101))

    with engine.connect() as connection:
        chat_message_ids = connection.execute(
            text(
                "SELECT direction, chat_message_id FROM conversation_messages "
                "ORDER BY position"
            )
        ).all()
    assert [tuple(row) for row in chat_message_ids][-2:] == [
        ("incoming", 101),
        ("outgoing", chat_channel.sent_message_ids[-1]),
    ]
