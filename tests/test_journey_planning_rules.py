from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from companion.core.journey_judging import (
    JourneyAnswer,
    JourneyItem,
    Judgement,
    apply_to_invitation,
    apply_to_step,
    list_items_raised,
    read_judgements,
)
from companion.core.journey_rules import (
    JourneyLimits,
    accept_invitation,
    apply_brush_off,
    new_journey,
    reach_step,
)
from companion.core.journeys import journeys_to_make
from companion.core.models import (
    Formulation,
    Journey,
    JourneyStage,
    JourneyStatus,
    JourneyStepStatus,
    Tier,
)
from tests.test_formulation_rules import EXPLORING, SUPPORTED, formulation

NOW = datetime(2026, 12, 6, 12, 0, tzinfo=UTC)
TOMORROW = datetime(2026, 12, 7, 0, 0, tzinfo=UTC)
LIMITS = JourneyLimits(
    active_at_once=1,
    asks_per_week=3,
    pause_after_no=timedelta(days=7),
    review_after=timedelta(days=14),
    rest_after_brush_offs=timedelta(days=3),
)


def supported() -> Formulation:
    """A Supported and relevant Formulation."""
    return formulation(status=SUPPORTED, recognised_at=NOW)


def made(
    the_formulation: Formulation | None = None,
    tier: Tier = Tier.REFLECT,
    journeys: Sequence[Journey] = (),
    formulations: Sequence[Formulation] | None = None,
    held_back_ids: frozenset[UUID] = frozenset(),
    declined: frozenset[tuple[UUID, JourneyStage]] = frozenset(),
) -> list[Journey]:
    """The Journeys to make for one Supported Formulation, with changes."""
    chosen = the_formulation or supported()
    return journeys_to_make(
        chosen.user_id,
        tier,
        journeys,
        formulations or [chosen],
        held_back_ids,
        NOW,
        declined,
    )


def test_a_supported_formulation_gets_a_reflect_journey_and_no_curiosity() -> None:
    the_formulation = supported()

    [journey] = made(the_formulation=the_formulation)

    assert journey.formulation_id == the_formulation.id
    assert journey.stage == JourneyStage.REFLECT
    assert journey.status == JourneyStatus.ACTIVE
    assert {step.status for step in journey.steps} == {JourneyStepStatus.PENDING}


def test_every_supported_formulation_without_one_gets_its_reflect_journey() -> None:
    first, second = supported(), supported()
    has_one = new_journey(first.user_id, first.id, JourneyStage.REFLECT, NOW)

    both = made(formulations=[first, second])
    assert [journey.formulation_id for journey in both] == [first.id, second.id]
    [journey] = made(formulations=[first, second], journeys=[has_one])
    assert journey.formulation_id == second.id


def test_no_journey_below_reflect() -> None:
    assert made(tier=Tier.UNDERSTAND) == []


def test_no_journey_for_a_formulation_not_supported_held_back_or_declined() -> None:
    exploring = formulation(status=EXPLORING)
    the_formulation = supported()

    assert made(the_formulation=exploring) == []
    assert (
        made(
            the_formulation=the_formulation,
            held_back_ids=frozenset({the_formulation.id}),
        )
        == []
    )
    assert (
        made(
            the_formulation=the_formulation,
            declined=frozenset({(the_formulation.id, JourneyStage.REFLECT)}),
        )
        == []
    )


def reflected(the_formulation: Formulation) -> Journey:
    """A Reflect Journey ended with its Reflection kept."""
    journey = new_journey(
        the_formulation.user_id, the_formulation.id, JourneyStage.REFLECT, NOW
    )
    for step in journey.steps:
        journey = reach_step(journey, step.id, NOW, "I see it now.")
    return journey


def test_an_act_tier_user_gets_an_act_journey_after_a_reflection() -> None:
    the_formulation = supported()

    [act] = made(
        the_formulation=the_formulation,
        tier=Tier.ACT,
        journeys=[reflected(the_formulation)],
    )

    assert (act.stage, act.formulation_id) == (JourneyStage.ACT, the_formulation.id)
    assert made(the_formulation, Tier.REFLECT, [reflected(the_formulation)]) == []
    assert (
        made(
            the_formulation,
            Tier.ACT,
            [reflected(the_formulation)],
            declined=frozenset({(the_formulation.id, JourneyStage.ACT)}),
        )
        == []
    )


def item(journey: Journey, invitation: bool = True) -> JourneyItem:
    """A Journey item raised, for the reader."""
    return JourneyItem(
        journey=journey,
        step=journey.steps[0],
        formulation=None,
        is_invitation=invitation,
    )


def a_journey() -> Journey:
    """A Reflect Journey with every step pending."""
    return new_journey(uuid4(), uuid4(), JourneyStage.REFLECT, NOW)


def test_an_ask_on_a_journey_not_started_is_its_stage_invitation() -> None:
    waiting = a_journey()
    started = accept_invitation(a_journey(), NOW, None)
    understand = new_journey(uuid4(), uuid4(), JourneyStage.UNDERSTAND, NOW)

    items = list_items_raised(
        [waiting, started, understand],
        {},
        [waiting.steps[0].id, started.steps[0].id, understand.steps[0].id],
    )

    assert [(found.journey.id, found.is_invitation) for found in items.values()] == [
        (waiting.id, True),
        (started.id, False),
        (understand.id, False),
    ]


def test_the_reader_keeps_known_answers_and_reads_times_in_the_users_time_zone() -> (
    None
):
    items = {1: item(a_journey()), 2: item(a_journey()), 3: item(a_journey())}
    answer = (
        'Here: {"journeys": ['
        '{"item": 1, "answer": "time", "time": "2026-12-10 19:00", "outcome": null},'
        '{"item": 1, "answer": "no"},'
        '{"item": 2, "answer": "maybe"},'
        '{"item": 3, "answer": "time", "time": "Thursday"},'
        '{"item": 9, "answer": "now"}]}'
    )

    judgements = read_judgements(answer, items, "Asia/Singapore")

    assert judgements is not None
    assert set(judgements) == {1, 3}
    assert judgements[1].answer == JourneyAnswer.TIME
    assert judgements[1].time == datetime(2026, 12, 10, 11, 0, tzinfo=UTC)
    assert judgements[3] == Judgement(answer=JourneyAnswer.NOT_NOW)
    assert read_judgements("not json", items, None) is None
    assert read_judgements('{"other": []}', items, None) is None


def test_applying_an_invitation_answer() -> None:
    journey = a_journey()

    def applied(answer: JourneyAnswer | None, on: Journey = journey) -> Journey | None:
        judgement = Judgement(answer=answer) if answer is not None else None
        return apply_to_invitation(on, judgement, NOW, LIMITS, TOMORROW).journey

    yes = applied(JourneyAnswer.NOW)
    assert yes is not None
    assert yes.steps[0].status == JourneyStepStatus.IN_PROGRESS

    later = NOW + timedelta(days=2)
    timed = apply_to_invitation(
        journey, Judgement(JourneyAnswer.TIME, time=later), NOW, LIMITS, TOMORROW
    ).journey
    assert timed is not None
    assert timed.steps[0].scheduled_at == later

    for until_tomorrow in (JourneyAnswer.NOT_NOW, None):
        resting = applied(until_tomorrow)
        assert resting is not None
        assert (resting.status, resting.pause_until) == (
            JourneyStatus.PAUSED,
            TOMORROW,
        )
        assert resting.no_count == 0

    first_no = applied(JourneyAnswer.NO)
    assert first_no is not None
    assert (first_no.status, first_no.no_count) == (JourneyStatus.PAUSED, 1)
    assert first_no.pause_until == NOW + LIMITS.pause_after_no
    assert applied(JourneyAnswer.NO, on=first_no) is None

    once = applied(JourneyAnswer.BRUSHED_OFF)
    assert once is not None
    assert (once.status, once.brush_offs) == (JourneyStatus.ACTIVE, 1)
    twice = applied(
        JourneyAnswer.BRUSHED_OFF,
        on=apply_brush_off(journey, NOW, LIMITS.rest_after_brush_offs),
    )
    assert twice is not None
    assert twice.status == JourneyStatus.PAUSED
    assert twice.brush_offs == 2


def test_applying_a_step_answer() -> None:
    journey = accept_invitation(a_journey(), NOW, None)
    step = journey.steps[0]
    later = NOW + timedelta(days=2)

    reached = apply_to_step(
        journey, step, Judgement(JourneyAnswer.REACHED, outcome="At work."), NOW, LIMITS
    ).journey
    scheduled = apply_to_step(
        journey, step, Judgement(JourneyAnswer.TIME, time=later), NOW, LIMITS
    ).journey
    brushed = apply_to_step(
        journey, step, Judgement(JourneyAnswer.BRUSHED_OFF), NOW, LIMITS
    ).journey
    not_reached = apply_to_step(
        journey, step, Judgement(JourneyAnswer.NOT_REACHED), NOW, LIMITS
    ).journey

    assert reached is not None and reached.steps[0].outcome == "At work."
    assert scheduled is not None and scheduled.steps[0].scheduled_at == later
    assert brushed is not None and brushed.brush_offs == 1
    assert not_reached == journey
