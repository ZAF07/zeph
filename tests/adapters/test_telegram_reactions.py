from companion.adapters.telegram.webhook import parse_reaction, parse_update
from companion.core.models import ChannelReaction
from tests.telegram_helpers import (
    TELEGRAM_CHAT_ID,
    TELEGRAM_USER_ID,
    emoji_reaction,
    telegram_reaction_update,
    telegram_text_update,
)


def test_an_emoji_reaction_reads_who_where_and_on_what() -> None:
    update = telegram_reaction_update(301, [emoji_reaction("😢")])

    assert parse_reaction(update) == ChannelReaction(
        sender_id=TELEGRAM_USER_ID,
        chat_id=TELEGRAM_CHAT_ID,
        message_id=301,
        emojis=("😢",),
        has_other_reaction=False,
    )


def test_several_emojis_are_read_in_order() -> None:
    update = telegram_reaction_update(301, [emoji_reaction("❤"), emoji_reaction("😂")])

    reaction = parse_reaction(update)

    assert reaction is not None
    assert reaction.emojis == ("❤", "😂")


def test_a_custom_emoji_reaction_is_another_reaction_with_no_emoji() -> None:
    update = telegram_reaction_update(
        301, [{"type": "custom_emoji", "custom_emoji_id": "5368324170671202286"}]
    )

    reaction = parse_reaction(update)

    assert reaction is not None
    assert reaction.emojis == ()
    assert reaction.has_other_reaction


def test_a_removed_reaction_has_nothing_on_the_message() -> None:
    update = telegram_reaction_update(301, [], old_reaction=[emoji_reaction("👍")])

    reaction = parse_reaction(update)

    assert reaction is not None
    assert reaction.emojis == ()
    assert not reaction.has_other_reaction


def test_a_reaction_with_no_user_is_not_read() -> None:
    update = telegram_reaction_update(301, [emoji_reaction("😢")])
    del update["message_reaction"]["user"]

    assert parse_reaction(update) is None


def test_a_reaction_with_no_message_id_is_not_read() -> None:
    update = telegram_reaction_update(301, [emoji_reaction("😢")])
    del update["message_reaction"]["message_id"]

    assert parse_reaction(update) is None


def test_a_message_update_is_not_a_reaction() -> None:
    assert parse_reaction(telegram_text_update("hi")) is None


def test_a_reaction_update_is_not_a_message() -> None:
    assert parse_update(telegram_reaction_update(301, [emoji_reaction("😢")])) is None
