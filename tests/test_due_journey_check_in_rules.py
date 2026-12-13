from dataclasses import replace
from uuid import uuid4

from companion.core.due_journey_check_ins import (
    EXPLORE_CHECK_IN,
    EXPLORE_IDEAS,
    describe_due_journey_for_check_in,
    what_the_message_does,
)
from companion.core.journey_manager import DueJourney
from companion.core.models import CheckInKind, JourneyStage
from tests.test_check_in_decision import facts
from tests.test_due_journey_rules import journey
from tests.test_formulation_rules import formulation

SNAPSHOT = facts().snapshot
HELLO = CheckInKind(id=uuid4(), name="A casual hello", description="Hi.", sort_order=0)
PICK_UP = CheckInKind(
    id=uuid4(),
    name="Picking up where we left off",
    description="A question.",
    sort_order=1,
    starts_due_journey=True,
)


def test_a_started_reflect_journey_is_re_anchored_in_one_line() -> None:
    due = DueJourney(
        journey(JourneyStage.REFLECT, started=True), "saying yes to everyone", None
    )

    told = what_the_message_does(due, SNAPSHOT)

    assert "Already started, at step Meaning" in told
    assert "last time we were looking at saying yes to everyone" in told


def test_an_understand_journey_asks_quietly_with_what_is_worth_learning() -> None:
    with_questions = replace(
        formulation(), exploration_questions=("Who do they lean on?",)
    )
    due = DueJourney(
        journey(JourneyStage.UNDERSTAND), "saying yes to everyone", with_questions
    )

    told = what_the_message_does(due, SNAPSHOT)

    assert told.startswith(EXPLORE_CHECK_IN)
    assert f"{EXPLORE_IDEAS}\n- Who do they lean on?" in told
    assert with_questions.hypothesis not in told


def test_nothing_is_said_when_no_offered_kind_starts_the_due_journey() -> None:
    due = DueJourney(journey(JourneyStage.UNDERSTAND), "saying yes", None)

    assert describe_due_journey_for_check_in([HELLO], due, SNAPSHOT) == ""
    assert describe_due_journey_for_check_in([HELLO, PICK_UP], None, SNAPSHOT) == ""
    assert '"Picking up where we left off"' in describe_due_journey_for_check_in(
        [HELLO, PICK_UP], due, SNAPSHOT
    )
