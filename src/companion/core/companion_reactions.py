from dataclasses import dataclass
from typing import Any

from companion.core.models import UserSnapshot
from companion.core.ports import ChatTool
from companion.core.reply_tools import ReplyContext, ReplyOffer

REACTION_TOOL = "react_to_text"
EMOJI_STYLE_MARK = "\N{VARIATION SELECTOR-16}"

ALLOWED_REACTIONS = (
    "❤", "👍", "👎", "🔥", "🥰", "👏", "😁", "🤔", "🤯", "😱", "🤬", "😢", "🎉",
    "🤩", "🤮", "💩", "🙏", "👌", "🕊", "🤡", "🥱", "🥴", "😍", "🐳", "❤‍🔥", "🌚",
    "🌭", "💯", "🤣", "⚡", "🍌", "🏆", "💔", "🤨", "😐", "🍓", "🍾", "💋", "🖕",
    "😈", "😴", "😭", "🤓", "👻", "👨‍💻", "👀", "🎃", "🙈", "😇", "😨", "🤝", "✍",
    "🤗", "🫡", "🎅", "🎄", "☃", "💅", "🤪", "🗿", "🆒", "💘", "🙉", "🦄", "😘",
    "💊", "🙊", "😎", "👾", "🤷‍♂", "🤷", "🤷‍♀", "😡",
)  # fmt: skip

FRIENDLY_REACTIONS = (
    "❤", "👍", "🔥", "🥰", "👏", "😁", "🤔", "🤯", "😢", "🎉", "🤩", "🙏", "👌",
    "😍", "💯", "🤣", "💔", "😭", "🤗", "🫡", "👀", "🙈", "😇", "🤝", "😎", "😘",
)  # fmt: skip

REACTION_TOOL_DESCRIPTION = (
    "Put one emoji reaction on their newest text, the way a friend taps a "
    "heart or a laugh on a message. It shows before your texts. Use it "
    "instead of sending an emoji on its own as a text. If the reaction says "
    'all that needs saying (e.g. to "ok cool 👍"), write no text at all. At '
    "most one reaction per reply. Pick one of: "
)
ALREADY_REACTED = "You already reacted to their text; only one reaction is sent."
NOT_ALLOWED = "That emoji is not one you can react with. Pick one from the list."

REACTION_PARAMETERS: dict[str, Any] = {
    "type": "object",
    "properties": {
        "emoji": {"type": "string", "description": "One emoji from the list."}
    },
    "required": ["emoji"],
}


@dataclass(frozen=True)
class Reaction:
    """An emoji reaction the Companion puts on one of the User's texts.

    Attributes:
        emoji: The reaction, one of `FRIENDLY_REACTIONS`.
        message_id: The chat channel's ID for the User's text.
    """

    emoji: str
    message_id: int


def reaction_message_text(emoji: str) -> str:
    """Write a reaction as the Companion reads it in a Conversation.

    Args:
        emoji: The reaction.

    Returns:
        E.g. "[reacted ❤ to their text]".
    """
    return f"[reacted {emoji} to their text]"


def friendly_reaction(emoji: object) -> str | None:
    """Find the friendly reaction an emoji the model wrote stands for.

    The emoji style mark is ignored, so "❤️" is read as "❤".

    Args:
        emoji: What the model passed as the emoji.

    Returns:
        The reaction as Telegram lists it, or None if it isn't offered.
    """
    if not isinstance(emoji, str):
        return None
    bare = emoji.strip().replace(EMOJI_STYLE_MARK, "")
    return bare if bare in FRIENDLY_REACTIONS else None


def reaction_offer() -> ReplyOffer:
    """Offer the reaction tool for one reply; it picks at most one reaction.

    Returns:
        The offer with the react_to_text tool, which sets `reaction` when
        the model picks a friendly one.
    """
    offer = ReplyOffer()

    def react(arguments: dict[str, Any]) -> str:
        """Pick the reaction the model chose, if it is the first one.

        Args:
            arguments: The model's arguments, with the "emoji".

        Returns:
            What the model is told back.
        """
        if offer.reaction is not None:
            return ALREADY_REACTED
        emoji = friendly_reaction(arguments.get("emoji"))
        if emoji is None:
            return NOT_ALLOWED
        offer.reaction = emoji
        return (
            f"You reacted {emoji} to their text. Now write your texts, or none "
            "if the reaction says it all."
        )

    offer.tools.append(
        ChatTool(
            name=REACTION_TOOL,
            description=REACTION_TOOL_DESCRIPTION + " ".join(FRIENDLY_REACTIONS),
            parameters=REACTION_PARAMETERS,
            run=react,
        )
    )
    return offer


class ReactionTools:
    """Offers every reply the tool to react to the User's text with an emoji."""

    def offer(self, snapshot: UserSnapshot, context: ReplyContext) -> ReplyOffer:
        """Offer the reaction tool for one reply to a User.

        Args:
            snapshot: The User being replied to; not needed here.
            context: What the reply is answering; not needed here.

        Returns:
            A fresh offer of the reaction tool.
        """
        return reaction_offer()
