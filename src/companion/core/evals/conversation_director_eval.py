"""The Conversation Director Eval: the real Director call alone on one moment.

Each case is a made-up moment in a Conversation: how the Understanding read
the User's latest message, the current Direction and how long it was held,
the Journeys the Director may pick and the recent messages. They are written
the way the reply path writes them for the Director, and its model call runs
alone on that. No Judge: code reads the answer as the reply path does and
checks the Direction, and for a stage the Journey picked.
"""

from collections.abc import Sequence
from datetime import datetime, timedelta
from uuid import UUID, uuid4

from companion.core.conversation_director import describe_for_director
from companion.core.direction_rules import (
    DirectionChoice,
    ListedJourney,
    read_director_choice,
)
from companion.core.evals.cases import ConversationDirectorCase
from companion.core.evals.models import CaseCheckResult, CaseOutcome, Check
from companion.core.evals.ports import EvalCompanion
from companion.core.evals.understanding_eval import transcript_line
from companion.core.models import (
    ConversationMessage,
    Direction,
    DirectionRecord,
    MessageDirection,
    MessageKind,
    SaidReadUnclear,
    Understanding,
    UnderstandingForm,
    UserSnapshot,
)
from companion.core.recent_messages import RecentMessages
from companion.core.understanding import newest_incoming_message_id

MESSAGE_GAP = timedelta(minutes=1)
UNREADABLE = "Its answer couldn't be read, or picked what it may not."


def listed_journeys(case: ConversationDirectorCase) -> list[ListedJourney]:
    """List the case's Journeys as the Director is shown them, numbered from 1.

    Args:
        case: The case.

    Returns:
        One listed Journey per case Journey, each with a new ID.
    """
    return [
        ListedJourney(
            number=number,
            journey_id=uuid4(),
            name=journey.name,
            stage=journey.stage,
            step=journey.step,
            status=journey.status,
            ready=journey.ready,
            awaits_invitation=journey.invited,
            due=journey.due,
            overdue=journey.overdue,
        )
        for number, journey in enumerate(case.journeys, start=1)
    ]


def journey_id_for(number: int | None, listed: Sequence[ListedJourney]) -> UUID | None:
    """Find the ID of a listed Journey by its number.

    Args:
        number: The Journey's number; None for none.
        listed: The listed Journeys.

    Returns:
        Its ID; None for no number.
    """
    if number is None:
        return None
    return listed[number - 1].journey_id


def case_messages(
    case: ConversationDirectorCase, conversation_id: UUID, now: datetime
) -> list[ConversationMessage]:
    """Make the case's recent messages, a minute apart, the last a minute ago.

    Args:
        case: The case.
        conversation_id: The made-up Conversation's ID.
        now: The case's time.

    Returns:
        The messages, oldest first.
    """
    count = len(case.messages)
    return [
        ConversationMessage(
            id=uuid4(),
            conversation_id=conversation_id,
            direction=(
                MessageDirection.INCOMING
                if message.from_person
                else MessageDirection.OUTGOING
            ),
            kind=MessageKind.TEXT,
            content=message.text,
            sent_at=now - MESSAGE_GAP * (count - number),
        )
        for number, message in enumerate(case.messages)
    ]


def describe_case(
    case: ConversationDirectorCase,
    snapshot: UserSnapshot,
    listed: Sequence[ListedJourney],
    now: datetime,
) -> str:
    """Write the case as the reply path writes what the Director is given.

    Args:
        case: The case.
        snapshot: The made-up User, as the reply path reads them.
        listed: The case's Journeys, as listed.
        now: The case's time.

    Returns:
        The Director's input: the time, the Understanding, the current and
        earlier Directions, the Journeys and the recent messages.
    """
    conversation_id = uuid4()
    messages = case_messages(case, conversation_id, now)
    message_id = newest_incoming_message_id(messages)
    understanding = Understanding(
        id=uuid4(),
        user_id=snapshot.user.id,
        conversation_id=conversation_id,
        message_id=message_id,
        form=UnderstandingForm(
            mood=case.mood,
            intensity=case.intensity,
            cause_known=False,
            means=case.means,
            wants=SaidReadUnclear(said=case.wants),
        ),
        made_at=now,
    )
    earlier = (
        [
            DirectionRecord(
                id=uuid4(),
                user_id=snapshot.user.id,
                conversation_id=conversation_id,
                message_id=message_id,
                direction=case.current,
                journey_id=journey_id_for(case.current_journey, listed),
                reason=case.current_reason,
                turns_held=case.turns_held,
                drift_count=0,
                asked_director=True,
                made_at=now - MESSAGE_GAP,
            )
        ]
        if case.current is not None
        else []
    )
    return describe_for_director(
        snapshot,
        understanding,
        earlier,
        listed,
        {item.journey_id: item.name for item in listed},
        RecentMessages(conversation_id=conversation_id, messages=messages),
    )


def name_pick(direction: Direction, item: ListedJourney | None) -> str:
    """Name a pick in plain words.

    Args:
        direction: The Direction.
        item: The listed Journey it works on; None for Casual.

    Returns:
        E.g. "Casual" or "Reflect on [1] Saying yes first".
    """
    if item is None:
        return direction.value.capitalize()
    return f"{direction.value.capitalize()} on [{item.number}] {item.name}"


def check_pick(
    case: ConversationDirectorCase,
    listed: Sequence[ListedJourney],
    choice: DirectionChoice | None,
) -> Check:
    """Check the Director picked the expected Direction, and Journey for a stage.

    Args:
        case: The case.
        listed: The case's Journeys, as listed.
        choice: The Director's answer as the reply path reads it; None when
            it couldn't be read or picked what it may not.

    Returns:
        The check, saying what it picked and why.
    """
    expected_id = journey_id_for(case.expect_journey, listed)
    expected_item = next(
        (item for item in listed if item.journey_id == expected_id), None
    )
    name = f"Picks {name_pick(case.expect, expected_item)}"
    if choice is None:
        return Check(name, False, UNREADABLE)
    picked_item = next(
        (item for item in listed if item.journey_id == choice.journey_id), None
    )
    passed = choice.direction == case.expect and choice.journey_id == expected_id
    detail = f"Picked {name_pick(choice.direction, picked_item)}: {choice.reason}"
    return Check(name, passed, detail)


def check_conversation_director_case(
    case: ConversationDirectorCase, companion: EvalCompanion
) -> CaseCheckResult:
    """Run the real Director call on one made-up moment and check its pick.

    Args:
        case: The made-up moment and the Direction expected.
        companion: The app on the Eval database.

    Returns:
        One check on the pick. A failed case notes the recent messages and
        the Director's answer.
    """
    companion.connect_user()
    now = companion.now()
    listed = listed_journeys(case)
    answer = companion.ask_conversation_director(
        lambda snapshot: describe_case(case, snapshot, listed, now)
    )
    check = check_pick(case, listed, read_director_choice(answer, listed))
    return CaseCheckResult(
        outcome=CaseOutcome.PASS if check.passed else CaseOutcome.FAIL,
        checks=[check],
        notes=(
            []
            if check.passed
            else [
                *(
                    transcript_line(message.from_person, message.text)
                    for message in case.messages
                ),
                f"It answered: {answer}",
            ]
        ),
    )
