from datetime import timedelta

from fastapi.testclient import TestClient
from sqlalchemy import Engine

from companion.adapters.postgres.repositories import build_postgres_repositories
from companion.core.models import join_instructions
from companion.core.recent_messages import RecentMessages
from companion.core.reply_brief import ReplyBrief
from companion.core.reply_tools import ReplyOffer
from companion.core.response_composition import (
    ANSWER_THE_QUESTION,
    ASKED_NOW_HEADING,
    BOUNDARIES_HEADING,
    GUIDANCE_HEADING,
    MEMORY_HEADING,
    OPTIONAL_EXTRAS_HEADING,
    PRIORITY_ORDER,
    ReplyInstructions,
    write_instructions,
)
from tests.fakes import (
    FakeAuthVerifier,
    FakeChatChannel,
    FakeClock,
    ScriptedChatModel,
)
from tests.telegram_helpers import send_to_webhook, telegram_text_update
from tests.test_check_in_sending import ONE_DAY, set_up_user_with_check_ins
from tests.test_reply_tools import (
    FakeProvider,
    add_user,
    build_composer,
    snapshot_for,
)
from tests.test_woven_in_check_ins import NOTE, weave_plan

QUESTION = "honestly what do you think I should do about the job?"


def positions(instructions: str, *pieces: str) -> list[int]:
    """Find where each piece starts in the instructions, failing if one is missing."""
    found = [instructions.find(piece) for piece in pieces]
    assert -1 not in found, dict(zip(pieces, found, strict=True))
    return found


def whole(instructions: ReplyInstructions) -> str:
    """Join the two parts into the one text the model reads.

    Args:
        instructions: The reply's instructions.

    Returns:
        The fixed part, then the part for this message.
    """
    return join_instructions(instructions.fixed, instructions.for_this_message)


def test_the_sections_come_in_priority_order_with_the_clash_rule_once() -> None:
    instructions = whole(
        write_instructions(
            voice="You are Zeph.",
            response_prompt="Reply in short texts.",
            boundaries=["Leave alone: their dog."],
            asked_now=["You can search the web."],
            guidance="Lead with a real read.",
            memory="They work at a bank.",
            optional_extras=["A Check-in is due."],
            time_now="Sunday 29 Nov 2026, 12:00",
        )
    )

    order = positions(
        instructions,
        "You are Zeph.",
        "Reply in short texts.",
        PRIORITY_ORDER,
        BOUNDARIES_HEADING,
        "Leave alone: their dog.",
        ASKED_NOW_HEADING,
        ANSWER_THE_QUESTION,
        "You can search the web.",
        GUIDANCE_HEADING,
        "Lead with a real read.",
        MEMORY_HEADING,
        "They work at a bank.",
        OPTIONAL_EXTRAS_HEADING,
        "A Check-in is due.",
    )
    assert order == sorted(order)
    assert instructions.count("the higher one wins") == 1


def test_the_fixed_part_ends_before_the_first_section() -> None:
    instructions = write_instructions(
        voice="You are Zeph.",
        response_prompt="Reply in short texts.",
        boundaries=["Leave alone: their dog."],
        asked_now=["You can search the web."],
        guidance="Lead with a real read.",
        memory="They work at a bank.",
        optional_extras=["A Check-in is due."],
        time_now="Sunday 29 Nov 2026, 12:00",
    )

    assert instructions.fixed == (
        f"You are Zeph.\n\nReply in short texts.\n\n{PRIORITY_ORDER}"
    )
    assert instructions.for_this_message.startswith("Time where they are now:")
    assert BOUNDARIES_HEADING in instructions.for_this_message


def test_the_fixed_part_is_the_same_whatever_the_message_needs() -> None:
    full = write_instructions(
        voice="You are Zeph.",
        response_prompt="Reply in short texts.",
        boundaries=["Leave alone: their dog."],
        asked_now=["You can search the web."],
        guidance="Lead with a real read.",
        memory="They work at a bank.",
        optional_extras=["A Check-in is due."],
        time_now="Sunday 29 Nov 2026, 12:00",
    )
    bare = write_instructions(
        voice="You are Zeph.",
        response_prompt="Reply in short texts.",
        boundaries=[],
        asked_now=[],
        guidance="",
        memory="",
        optional_extras=[],
        time_now="Monday 30 Nov 2026, 09:00",
    )

    assert full.fixed == bare.fixed


def test_a_level_with_nothing_in_it_is_left_out_but_the_question_rule_stays() -> None:
    instructions = whole(
        write_instructions(
            voice="You are Zeph.",
            response_prompt="Reply in short texts.",
            boundaries=[""],
            asked_now=[],
            guidance="",
            memory="",
            optional_extras=["", ""],
            time_now="Sunday 29 Nov 2026, 12:00",
        )
    )

    assert BOUNDARIES_HEADING not in instructions
    assert GUIDANCE_HEADING not in instructions
    assert MEMORY_HEADING not in instructions
    assert OPTIONAL_EXTRAS_HEADING not in instructions
    assert f"{ASKED_NOW_HEADING}\n\n{ANSWER_THE_QUESTION}" in instructions


def test_the_composer_puts_each_input_at_its_level(engine: Engine) -> None:
    repositories = build_postgres_repositories(engine)
    user = add_user(repositories)
    chat_model = ScriptedChatModel()
    chat_model.script("hey")
    composer = build_composer(
        repositories,
        chat_model,
        [FakeProvider(ReplyOffer(instructions="You can change their settings."))],
    )

    composer.compose(
        RecentMessages(user.id, []),
        snapshot_for(user),
        ReplyBrief(
            aim="Lead with a real read.",
            knowledge="Breathing helps.",
            boundaries=("Leave alone: their dog.",),
            woven_check_in="A Check-in is due.",
        ),
        memory="They work at a bank.",
        data_deletion_note="They cancelled deleting their data.",
    )

    [call] = chat_model.calls
    assert call.fixed_instructions.endswith(PRIORITY_ORDER)
    assert call.message_instructions.startswith(
        "Time where they are now: Saturday 14 Nov 2026, 09:00."
    )
    order = positions(
        call.instructions,
        "They cancelled deleting their data.",
        "Leave alone: their dog.",
        ANSWER_THE_QUESTION,
        "You can change their settings.",
        "Lead with a real read.",
        "They work at a bank.",
        OPTIONAL_EXTRAS_HEADING,
        "A Check-in is due.",
        "Breathing helps.",
    )
    assert order == sorted(order)


def test_a_direct_question_is_answered_before_any_optional_extra(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    clock: FakeClock,
) -> None:
    set_up_user_with_check_ins(client, auth_verifier, chat_channel)
    clock.advance(ONE_DAY - timedelta(minutes=5))
    chat_model.script("oh no, what happened?")
    send_to_webhook(client, telegram_text_update("work was a lot today"))
    clock.advance(timedelta(minutes=5))
    chat_model.script_casual_planner(weave_plan())
    chat_model.script("here's my honest read")

    send_to_webhook(client, telegram_text_update(QUESTION))

    reply_call = chat_model.calls[-1]
    assert QUESTION in reply_call.history[-1].text
    question_at, extras_at, check_in_at = positions(
        reply_call.instructions,
        ANSWER_THE_QUESTION,
        OPTIONAL_EXTRAS_HEADING,
        NOTE,
    )
    assert question_at < extras_at < check_in_at
