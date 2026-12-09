from datetime import timedelta
from uuid import uuid4

from companion.core.formulation_rules import apply_reaction, is_recognised
from companion.core.journey_rules import reach_step, step_of, understand_journey_for
from companion.core.models import (
    EvidenceContext,
    Formulation,
    FormulationReaction,
    Journey,
    JourneyStatus,
    JourneyStepName,
    JourneyStepStatus,
    RecognitionPoint,
    RecognitionPointMet,
)
from companion.core.recognition_rules import (
    is_summary_due,
    missing_points,
    points_met,
    recognise_reached,
    summary_aim,
    summary_due_journey,
    with_recognition,
)
from tests.test_formulation_rules import (
    EXPLORING,
    NOW,
    SUPPORTED,
    counts,
    formulation,
)

UNDERSTANDS = "so I say yes because his being annoyed feels worse"
RECOGNISES = "like last week when my manager asked me to cover the weekend"
CONNECTS = "I couldn't stand that feeling"
SHARED_AT = NOW - timedelta(days=2)


def met(point: RecognitionPoint, quote: str, days_ago: int = 1) -> RecognitionPointMet:
    """Build a Recognition point met, with its context."""
    return RecognitionPointMet(
        id=uuid4(),
        user_id=uuid4(),
        formulation_id=uuid4(),
        conversation_id=uuid4(),
        point=point,
        quote=quote,
        context=EvidenceContext((), "a note"),
        met_at=NOW - timedelta(days=days_ago),
    )


ALL_THREE = [
    met(RecognitionPoint.UNDERSTANDS, UNDERSTANDS),
    met(RecognitionPoint.RECOGNISES, RECOGNISES),
    met(RecognitionPoint.CONNECTS, CONNECTS),
]


def test_all_three_points_and_three_observations_recognise_it() -> None:
    recognised = with_recognition(
        formulation(status=EXPLORING, shared_at=SHARED_AT),
        points_met(ALL_THREE, SHARED_AT),
        counts(supporting=3),
        NOW,
    )

    assert recognised.status == SUPPORTED
    assert recognised.recognised_at == NOW


def test_two_points_dont_recognise_it() -> None:
    not_yet = with_recognition(
        formulation(status=EXPLORING, shared_at=SHARED_AT),
        points_met(ALL_THREE[:2], SHARED_AT),
        counts(supporting=5),
        NOW,
    )

    assert not_yet.status == EXPLORING
    assert not_yet.recognised_at is None


def test_three_points_with_two_observations_dont_recognise_it_yet() -> None:
    not_yet = with_recognition(
        formulation(status=EXPLORING, shared_at=SHARED_AT),
        points_met(ALL_THREE, SHARED_AT),
        counts(supporting=2),
        NOW,
    )

    assert not_yet.status == EXPLORING
    assert not_yet.recognised_at == NOW
    assert not is_recognised(not_yet)


def test_a_point_met_before_it_was_last_shared_doesnt_count() -> None:
    before = [*ALL_THREE[:2], met(RecognitionPoint.CONNECTS, CONNECTS, days_ago=5)]

    assert points_met(before, SHARED_AT) == {
        RecognitionPoint.UNDERSTANDS,
        RecognitionPoint.RECOGNISES,
    }
    assert points_met(ALL_THREE, None) == frozenset()


def test_missing_points_are_listed_in_order() -> None:
    assert missing_points(frozenset({RecognitionPoint.RECOGNISES})) == [
        RecognitionPoint.UNDERSTANDS,
        RecognitionPoint.CONNECTS,
    ]


def test_a_bare_yes_judged_recognised_doesnt_count_toward_supported() -> None:
    reacted = apply_reaction(
        formulation(status=EXPLORING, shared_at=SHARED_AT),
        FormulationReaction.RECOGNISED,
        counts(supporting=4),
        NOW,
    )

    assert reacted.recognised_at is None
    assert reacted.reacted_at == NOW


def test_recognise_is_reached_once_it_is_supported_and_the_journey_ends() -> None:
    supported = formulation(status=SUPPORTED, shared_at=SHARED_AT, recognised_at=NOW)
    journey = understand_journey_for(supported, NOW)
    assert journey is not None
    journey = reach_step(
        journey, step_of(journey, JourneyStepName.VALIDATE).id, NOW, "yes"
    )

    reached = recognise_reached(journey, supported, ALL_THREE, NOW)

    recognise = step_of(reached, JourneyStepName.RECOGNISE)
    assert recognise.status == JourneyStepStatus.REACHED
    assert recognise.outcome == UNDERSTANDS
    assert reached.status == JourneyStatus.ENDED


def test_recognise_stays_open_while_it_isnt_supported() -> None:
    exploring = formulation(status=EXPLORING, shared_at=SHARED_AT, recognised_at=NOW)
    journey = understand_journey_for(exploring, NOW)
    assert journey is not None

    assert recognise_reached(journey, exploring, ALL_THREE, NOW) == journey


def test_the_summary_is_due_until_it_is_given() -> None:
    supported = formulation(status=SUPPORTED, recognised_at=NOW)

    assert is_summary_due(supported)
    assert not is_summary_due(
        formulation(status=SUPPORTED, recognised_at=NOW, recognition_summed_up_at=NOW)
    )
    assert not is_summary_due(formulation(status=EXPLORING, recognised_at=NOW))


def test_the_summary_aim_uses_their_words_and_offers_reflect_only_when_invited() -> (
    None
):
    supported = formulation(status=SUPPORTED, recognised_at=NOW)

    with_offer = summary_aim(supported, ALL_THREE, offers_reflect=True)
    without = summary_aim(supported, ALL_THREE, offers_reflect=False)

    for aim in (with_offer, without):
        assert UNDERSTANDS in aim
        assert RECOGNISES in aim
        assert CONNECTS in aim
        assert "Dashboard" in aim
    assert "Reflect" in with_offer
    assert "Reflect" not in without


def test_the_journey_owed_a_summary_is_the_recognised_ones() -> None:
    supported = formulation(status=SUPPORTED, shared_at=SHARED_AT, recognised_at=NOW)
    summed_up = formulation(
        status=SUPPORTED,
        shared_at=SHARED_AT,
        recognised_at=NOW,
        recognition_summed_up_at=NOW,
    )
    exploring = formulation(status=EXPLORING, shared_at=SHARED_AT)
    journeys = [recognised_journey(item) for item in (summed_up, exploring, supported)]
    at_validate = understand_journey_for(supported, NOW)
    assert at_validate is not None
    by_id = {item.id: item for item in (supported, summed_up, exploring)}

    owed = summary_due_journey(journeys, by_id)

    assert owed is not None
    assert owed.formulation_id == supported.id
    assert summary_due_journey(journeys[:2], by_id) is None
    assert summary_due_journey([at_validate], by_id) is None


def recognised_journey(item: Formulation) -> Journey:
    """An Understand Journey with Validate and Recognise reached."""
    journey = understand_journey_for(item, NOW)
    assert journey is not None
    for name in (JourneyStepName.VALIDATE, JourneyStepName.RECOGNISE):
        journey = reach_step(journey, step_of(journey, name).id, NOW, None)
    return journey


def test_the_summary_aim_shows_each_point_with_its_context() -> None:
    supported = formulation(status=SUPPORTED, recognised_at=NOW)

    aim = summary_aim(supported, ALL_THREE, offers_reflect=False)

    assert aim.count("What it shows: a note") == len(ALL_THREE)
