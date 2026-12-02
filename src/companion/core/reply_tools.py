from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from typing import Protocol
from uuid import UUID

from companion.core.models import (
    LibrarySticker,
    PersonalSticker,
    SharedPhoto,
    UserSnapshot,
)
from companion.core.ports import ChatTool

Attachment = LibrarySticker | PersonalSticker | SharedPhoto


@dataclass(frozen=True)
class ReplyContext:
    """What a reply is answering, beyond the User, for picking its tools.

    Attributes:
        conversation_id: The Conversation being replied in.
        shared_photo_ids: The User's Shared Photos that matter for the
            message, which the reply may send one of; empty if none.
    """

    conversation_id: UUID
    shared_photo_ids: Sequence[UUID] = ()


@dataclass
class ReplyOffer:
    """The tools one provider offers a reply, and what they picked.

    Attributes:
        tools: The tools the reply may call; empty when none fit.
        instructions: What to add to the reply's instructions; "" if nothing.
        picked: The sticker or Shared Photo a tool picked while the reply was
            written, to send after its text; None until one is picked.
        reaction: The emoji a tool picked to react to the User's newest text
            with, before the reply's texts; None until one is picked.
        closing_text: A fixed text a tool asked to send, word for word, as
            the last text message of the reply; "" if none.
        correction: Reads the reply as written and returns what to tell the
            model before it writes the reply again, e.g. that it said a
            setting was changed but called no tool; "" when the reply may
            go as it is. None when the provider checks nothing.
    """

    tools: list[ChatTool] = field(default_factory=list)
    instructions: str = ""
    picked: Attachment | None = None
    reaction: str | None = None
    closing_text: str = ""
    correction: Callable[[str], str] | None = None


@dataclass(frozen=True)
class ReplyGuidance:
    """What the Reply Plan adds to the reply's instructions, by priority.

    Attributes:
        boundaries: The Life Threads to leave alone, each with why, and
            the topics they asked Zeph to drop; "" if none.
        plan: The Need's "how to reply", the Moves' "how to do it", the
            nuance and mood, the "ask why" note when it applies, the Life
            Threads to bring up and the Curiosity to ask; "" if none.
        past_days: The past days it read with the past-day tool, word for
            word or saying none are kept; "" if it read none.
    """

    boundaries: str = ""
    plan: str = ""
    past_days: str = ""


NO_GUIDANCE = ReplyGuidance()


class ReplyToolProvider(Protocol):
    """Offers a reply the tools of one Feature, when it works for the User."""

    def offer(self, snapshot: UserSnapshot, context: ReplyContext) -> ReplyOffer:
        """Pick the tools and instructions for one reply.

        Args:
            snapshot: The User being replied to.
            context: What the reply is answering.

        Returns:
            The offer; an empty one when the Feature doesn't work for them.
        """
        ...
