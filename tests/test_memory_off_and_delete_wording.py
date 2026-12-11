from typing import Any

from fastapi.testclient import TestClient

from tests.fakes import FakeAuthVerifier, FakeChatChannel, ScriptedChatModel, ToolCall
from tests.telegram_helpers import owner_headers
from tests.test_check_in_sending import set_up_user_with_check_ins
from tests.test_settings_via_chat import reply_call


def test_the_delete_my_data_lines_in_chat_mention_private_notes(
    seeded_settings: dict[str, Any],
) -> None:
    assert "private notes" in seeded_settings["data_deleted_reply"]
    assert "private notes" in seeded_settings["data_deletion_started_note"]


def test_admins_can_edit_the_delete_my_data_lines(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
) -> None:
    set_up_user_with_check_ins(client, auth_verifier, chat_channel)
    admin = owner_headers(client, auth_verifier)
    saved = client.patch(
        "/api/admin/settings",
        json={
            "values": {
                "data_deletion_started_note": 'Edited. Ask for "{word}".',
                "data_deleted_reply": "Edited deleted reply.",
            }
        },
        headers=admin,
    )
    assert saved.status_code == 200

    started = reply_call(
        client,
        chat_model,
        "delete my data",
        ToolCall("start_deleting_my_data", {}),
        "Sure.",
    )
    assert started.tool_results[0].startswith("Edited. Ask for ")


def test_the_memory_off_line_is_no_longer_a_platform_setting(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    seeded_settings: dict[str, Any],
) -> None:
    admin = owner_headers(client, auth_verifier)

    settings = client.get("/api/admin/settings", headers=admin).json()["settings"]

    assert "memory_off_chat_line" not in settings
    assert "memory_off_chat_line" not in seeded_settings


def test_the_delete_prompt_must_keep_the_confirmation_word_placeholder(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
) -> None:
    admin = owner_headers(client, auth_verifier)

    saved = client.patch(
        "/api/admin/settings",
        json={"values": {"data_deletion_started_note": "No word here."}},
        headers=admin,
    )

    assert saved.status_code == 422
