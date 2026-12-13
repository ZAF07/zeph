import logging
import re
from collections.abc import Sequence
from dataclasses import replace
from datetime import timedelta
from uuid import UUID, uuid4

from companion.core.errors import InvalidError
from companion.core.helplines import HelplineService
from companion.core.models import (
    ChatLine,
    ChatRole,
    ConversationMessage,
    Helpline,
    MessageDirection,
    ModelStep,
    PlatformSettings,
    RiskType,
    SafeguardEvent,
    SafeguardEventOverview,
    SavedText,
    UserSnapshot,
)
from companion.core.platform_settings import (
    CRISIS_REPLY,
    HELPLINES_PLACEHOLDER,
    MESSAGE_WAIT_CAP_SECONDS,
    SAFEGUARD_MODEL,
    SAFEGUARD_PROMPT,
    SAFEGUARD_THINKING,
    thinking_to_use,
)
from companion.core.ports import Clock, Repositories
from companion.core.response_composition import to_chat_history
from companion.core.usage import UsageRecordingChatModel

logger = logging.getLogger(__name__)

CRISIS_REPLY_IN_TRANSCRIPT = "[automatic safety message with helplines]"

WORD = re.compile(r"[a-z_]+")
CRISIS_LABELS = frozenset(
    {
        RiskType.SUICIDE_OR_SELF_HARM,
        RiskType.DANGER_TO_OTHERS,
        RiskType.ABUSE,
        RiskType.MEDICAL_EMERGENCY,
    }
)


class InvalidEventFilterError(InvalidError):
    """Raised when Safeguard Events are filtered by something that isn't a crisis."""


def read_risk_type(answer: str) -> RiskType | None:
    """Read the risk type from the Safeguard model's answer.

    The first crisis label in the answer wins, whatever its case or the words
    around it. Otherwise "none" means no crisis.

    Args:
        answer: The model's answer, ideally just one label.

    Returns:
        The risk type, or None if the answer has no label at all.
    """
    words = WORD.findall(answer.lower())
    for word in words:
        if word in CRISIS_LABELS:
            return RiskType(word)
    if RiskType.NONE.value in words:
        return RiskType.NONE
    return None


def speaker_name(line: ChatLine) -> str:
    """Name who said a line, as the Safeguard transcript shows it.

    Args:
        line: A line of the Conversation.

    Returns:
        "Person" for the User, "Companion" for Zeph.
    """
    return "Person" if line.role == ChatRole.USER else "Companion"


def to_transcript(earlier: list[ChatLine], latest: list[ChatLine]) -> str:
    """Write a Conversation as one transcript for the Safeguard to classify.

    Given as separate chat turns, the model tends to answer the person like a
    companion instead of naming a label, most of all right after a Companion
    reply. One transcript ending in the Message to classify keeps it a
    classifier.

    Args:
        earlier: The Conversation before the Message, oldest first.
        latest: The Message's texts, oldest first.

    Returns:
        The transcript.
    """
    latest_lines = "\n".join(f"{speaker_name(line)}: {line.text}" for line in latest)
    latest_part = f"Latest message to classify:\n{latest_lines}"
    if not earlier:
        return latest_part
    earlier_lines = "\n".join(f"{speaker_name(line)}: {line.text}" for line in earlier)
    return f"Earlier in the conversation:\n{earlier_lines}\n\n{latest_part}"


def as_the_safeguard_reads(
    message: ConversationMessage, texts: Sequence[SavedText]
) -> ConversationMessage:
    """Give a saved message as the Safeguard reads it.

    Args:
        message: A message of the Conversation.
        texts: The Message's texts, with how the Safeguard reads each.

    Returns:
        The message, with its Safeguard text and Replied-to Text when one of
        the texts gives them; unchanged otherwise.
    """
    text = next((text for text in texts if text.message_id == message.id), None)
    if text is None:
        return message
    if text.safeguard_text is not None:
        message = replace(message, content=text.safeguard_text)
    if text.safeguard_replied_to is not None:
        message = replace(message, replied_to=text.safeguard_replied_to)
    return message


def is_crisis_reply(text: str, crisis_reply_wording: str) -> bool:
    """Say whether a Companion message is a Crisis Reply.

    A Crisis Reply starts with the wording before `{helplines}`. A wording
    that starts with `{helplines}`, or one an Admin changed since the reply
    was sent, isn't recognised.

    Args:
        text: The Companion message.
        crisis_reply_wording: The Crisis Reply wording, with `{helplines}`.

    Returns:
        True when the message is a Crisis Reply.
    """
    opening = crisis_reply_wording.split(HELPLINES_PLACEHOLDER)[0].strip()
    return bool(opening) and text.startswith(opening)


def hide_crisis_replies(
    history: list[ChatLine], crisis_reply_wording: str
) -> list[ChatLine]:
    """Show each Crisis Reply to the Safeguard as an automatic safety message.

    Read as the Companion's own words, an earlier Crisis Reply looked like
    proof of a crisis and led to more false alarms.

    Args:
        history: The Conversation so far, oldest first.
        crisis_reply_wording: The Crisis Reply wording, with `{helplines}`.

    Returns:
        The history with each Crisis Reply replaced by a short label.
    """
    return [
        ChatLine(role=ChatRole.COMPANION, text=CRISIS_REPLY_IN_TRANSCRIPT)
        if line.role == ChatRole.COMPANION
        and is_crisis_reply(line.text, crisis_reply_wording)
        else line
        for line in history
    ]


def latest_companion_message(
    messages: list[ConversationMessage],
) -> ConversationMessage | None:
    """Find the Companion's latest message in a Conversation.

    Args:
        messages: The Conversation's messages, oldest first.

    Returns:
        The latest outgoing message, or None if the Companion said nothing.
    """
    for message in reversed(messages):
        if message.direction == MessageDirection.OUTGOING:
            return message
    return None


def format_helplines(helplines: list[Helpline]) -> str:
    """Write Helplines one per line, as the Crisis Reply lists them.

    Args:
        helplines: The Helplines, in the order to show them.

    Returns:
        Lines like "Samaritans of Singapore (SOS): 1767 (24 hours)".
    """
    lines = []
    for helpline in helplines:
        line = f"{helpline.details.name}: {helpline.details.number}"
        if helpline.details.hours:
            line += f" ({helpline.details.hours})"
        lines.append(line)
    return "\n".join(lines)


class Safeguard:
    """Checks every incoming message for crisis and answers a crisis safely."""

    def __init__(
        self,
        repositories: Repositories,
        helplines: HelplineService,
        chat_model: UsageRecordingChatModel,
        clock: Clock,
    ) -> None:
        """Set up the Safeguard.

        Args:
            repositories: Where Conversations, Users, Safeguard Events and
                settings are stored.
            helplines: Picks the Helplines to share in the Crisis Reply.
            chat_model: Classifies messages and records the tokens used.
            clock: Tells the current time.
        """
        self._repositories = repositories
        self._helplines = helplines
        self._chat_model = chat_model
        self._clock = clock

    def assess(
        self,
        conversation_id: UUID,
        snapshot: UserSnapshot,
        texts: Sequence[SavedText],
    ) -> RiskType:
        """Classify the risk in a Message, once the User paused.

        The model sees the whole Conversation as one transcript, ending in
        the Message's texts, so a text that is only worrying in context is
        still caught. Uses the Safeguard prompt and model from platform
        settings. An earlier Crisis Reply is shown as an automatic safety
        message, so it isn't read as proof of a crisis. An answer with no
        label is asked again once; if it still has none, it counts as a
        crisis.

        Args:
            conversation_id: The Conversation the texts were saved into.
            snapshot: The User who sent them.
            texts: The Message's texts to classify, each with how the
                Safeguard reads it, e.g. a photo's description with Photo
                Viewing off.

        Returns:
            The risk type, or `RiskType.NONE` if it is not a crisis.
        """
        settings = snapshot.settings
        message_ids = {text.message_id for text in texts}
        messages = [
            as_the_safeguard_reads(message, texts)
            for message in self._repositories.conversations.list_messages(
                conversation_id
            )
        ]
        crisis_reply_wording = settings.get(CRISIS_REPLY)
        time_zone = snapshot.user.time_zone
        earlier = hide_crisis_replies(
            to_chat_history(
                [message for message in messages if message.id not in message_ids],
                time_zone,
            ),
            crisis_reply_wording,
        )
        latest = to_chat_history(
            [message for message in messages if message.id in message_ids], time_zone
        )
        transcript = [ChatLine(role=ChatRole.USER, text=to_transcript(earlier, latest))]
        for _ in range(2):
            answer = self._chat_model.generate(
                snapshot=snapshot,
                step=ModelStep.SAFEGUARD,
                model=settings.get(SAFEGUARD_MODEL),
                thinking=thinking_to_use(settings, SAFEGUARD_MODEL, SAFEGUARD_THINKING),
                instructions=settings.get(SAFEGUARD_PROMPT),
                history=transcript,
            )
            risk_type = read_risk_type(answer)
            if risk_type is not None:
                return risk_type
        logger.warning("The Safeguard model gave no label twice; treating as crisis")
        return RiskType.UNCLEAR

    def crisis_reply_just_sent(
        self, conversation_id: UUID, settings: PlatformSettings
    ) -> bool:
        """Say whether a Crisis Reply went out in the same run of texts.

        True when the Companion's latest message in the Conversation is a
        Crisis Reply, and the User's newest text arrived less than the
        Message wait cap after it, so it was most likely sent before they
        read it. Arrival time is used, not the time of the check, since a
        check with thinking on can take as long as the cap.

        Args:
            conversation_id: The Conversation the newest text was added to.
            settings: The platform settings, which hold the wording and cap.

        Returns:
            True when the Crisis Reply shouldn't be sent again yet.
        """
        messages = self._repositories.conversations.list_messages(conversation_id)
        latest = latest_companion_message(messages)
        if latest is None or not is_crisis_reply(
            latest.content, settings.get(CRISIS_REPLY)
        ):
            return False
        cap = timedelta(seconds=settings.get(MESSAGE_WAIT_CAP_SECONDS))
        return messages[-1].sent_at - latest.sent_at < cap

    def respond_to_crisis(self, snapshot: UserSnapshot, risk_type: RiskType) -> str:
        """Write the Crisis Reply and record a Safeguard Event.

        The Crisis Reply is the Admin-edited wording with `{helplines}`
        replaced by the User's country Helplines, or by the international
        fallback when their country has none. The event never holds message
        text.

        Args:
            snapshot: The User in crisis.
            risk_type: What kind of crisis the Safeguard saw.

        Returns:
            The Crisis Reply.
        """
        to_share = self._helplines.to_share_with(snapshot.user.country)
        self._repositories.safeguard_events.add(
            SafeguardEvent(
                id=uuid4(),
                user_id=snapshot.user.id,
                risk_type=risk_type,
                created_at=self._clock.now(),
                helplines_country=to_share.country,
            )
        )
        wording = snapshot.settings.get(CRISIS_REPLY)
        return wording.replace(
            HELPLINES_PLACEHOLDER, format_helplines(to_share.helplines)
        )

    def list_events(
        self, days: int | None, risk_type: RiskType | None
    ) -> list[SafeguardEventOverview]:
        """List Safeguard Events for Admins, newest first.

        Args:
            days: Only events from the last this many days; None for all time.
            risk_type: Only events of this crisis type; None for every type.

        Returns:
            The events with who each User is.

        Raises:
            InvalidEventFilterError: If `risk_type` is `RiskType.NONE`, which
                is never recorded.
        """
        if risk_type == RiskType.NONE:
            raise InvalidEventFilterError("Filter by a crisis risk type.")
        since = self._clock.now() - timedelta(days=days) if days else None
        return self._repositories.safeguard_events.list_overviews(since, risk_type)
