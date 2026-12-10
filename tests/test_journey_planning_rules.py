from collections.abc import Sequence
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from companion.core.journey_judging import (
    AppliedJudgement,
    JourneyAnswer,
    JourneyItem,
    Judgement,
    apply_to_invitation,
    apply_to_step,
    read_judgements,
)
from companion.core.journey_rules import (
    JourneyLimits,
    accept_invitation,
    apply_brush_off,
    apply_no,
    new_journey,
    start_step,
)
from companion.core.journeys import (
    PlannedInvitation,
    invitation_curiosity,
    plan_invitation,
)
from companion.core.models import (
    Curiosity,
    CuriosityAim,
    CuriosityState,
    Formulation,
    Journey,
    JourneyStage,
    JourneyStatus,
    JourneyStepStatus,
    Tier,
)
from tests.test_formulation_rules import EXPLORING, SUPPORTED, formulation

NOW = datetime(2026, 12, 6, 12, 0, tzinfo=UTC)
TODAY = NOW.date()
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


def plan(
    the_formulation: Formulation | None = None,
    tier: Tier = Tier.REFLECT,
    journeys: Sequence[Journey] = (),
    formulations: Sequence[Formulation] | None = None,
    held_back_ids: frozenset[UUID] = frozenset(),
    open_invitations: Sequence[Curiosity] = (),
    declined: frozenset[tuple[UUID, JourneyStage]] = frozenset(),
) -> PlannedInvitation | None:
    """Plan the invitation for one Supported Formulation, with changes."""
    chosen = the_formulation or supported()
    return plan_invitation(
        chosen.user_id,
        tier,
        journeys,
        formulations or [chosen],
        held_back_ids,
        open_invitations,
        LIMITS,
        NOW,
        declined,
    )


def test_a_supported_formulation_gets_a_journey_and_a_start_reflect_invitation() -> (
    None
):
    the_formulation = supported()

    planned = plan(the_formulation=the_formulation)

    assert planned is not None
    assert planned.is_new_journey
    assert planned.journey.formulation_id == the_formulation.id
    assert planned.curiosity.aim == CuriosityAim.JOURNEY_INVITATION
    assert planned.curiosity.journey_step_id == planned.journey.steps[0].id
    assert planned.curiosity.goal


def test_no_invitation_below_reflect_or_while_one_is_open() -> None:
    planned = plan()
    assert planned is not None

    assert plan(tier=Tier.UNDERSTAND) is None
    assert plan(open_invitations=[planned.curiosity]) is None


def test_no_invitation_for_a_formulation_not_supported_held_back_or_declined() -> None:
    exploring = formulation(status=EXPLORING)
    the_formulation = supported()

    assert plan(the_formulation=exploring) is None
    assert (
        plan(
            the_formulation=the_formulation,
            held_back_ids=frozenset({the_formulation.id}),
        )
        is None
    )
    assert (
        plan(
            the_formulation=the_formulation,
            declined=frozenset({(the_formulation.id, JourneyStage.REFLECT)}),
        )
        is None
    )


def test_no_new_journey_once_the_active_limit_is_full() -> None:
    the_formulation = supported()
    other = supported()
    full = accept_invitation(
        new_journey(other.user_id, other.id, JourneyStage.REFLECT, NOW), NOW, None
    )

    assert (
        plan(
            the_formulation=the_formulation,
            formulations=[the_formulation, other],
            journeys=[full],
        )
        is None
    )


def test_a_journey_whose_rest_after_a_no_is_over_is_asked_about_once_more() -> None:
    the_formulation = supported()
    journey = new_journey(
        the_formulation.user_id, the_formulation.id, JourneyStage.REFLECT, NOW
    )
    resting = apply_no(journey, NOW - timedelta(days=8), LIMITS.pause_after_no)
    assert resting is not None
    rest_over = replace(
        resting, status=JourneyStatus.ACTIVE, pause_until=None, paused_at=None
    )

    planned = plan(the_formulation=the_formulation, journeys=[rest_over])

    assert plan(the_formulation=the_formulation, journeys=[resting]) is None
    assert planned is not None
    assert not planned.is_new_journey
    assert "Ask once more" in planned.curiosity.question


def test_a_journey_whose_rest_after_brush_offs_is_over_is_invited_again() -> None:
    the_formulation = supported()
    journey = new_journey(
        the_formulation.user_id, the_formulation.id, JourneyStage.REFLECT, NOW
    )
    rest_over = replace(journey, brush_offs=0)

    planned = plan(the_formulation=the_formulation, journeys=[rest_over])

    assert planned is not None
    assert not planned.is_new_journey
    assert "Ask once more" not in planned.curiosity.question


def test_no_journey_is_invited_again_while_the_active_limit_is_full() -> None:
    the_formulation = supported()
    rest_over = new_journey(
        the_formulation.user_id, the_formulation.id, JourneyStage.REFLECT, NOW
    )
    other = new_journey(the_formulation.user_id, uuid4(), JourneyStage.REFLECT, NOW)
    on_it = start_step(other, other.steps[0].id, NOW)

    assert plan(the_formulation=the_formulation, journeys=[rest_over, on_it]) is None


def item(journey: Journey, invited: bool = True) -> JourneyItem:
    """A Journey item raised, for the reader."""
    curiosity = (
        invitation_curiosity(journey, supported(), NOW, ask_again=False)
        if invited
        else None
    )
    return JourneyItem(
        journey=journey,
        step=journey.steps[0],
        formulation=None,
        invitation=curiosity,
    )


def a_journey() -> Journey:
    """A Reflect Journey with every step pending."""
    return new_journey(uuid4(), uuid4(), JourneyStage.REFLECT, NOW)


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
    invitation = invitation_curiosity(journey, supported(), NOW, ask_again=False)
    assert invitation is not None
    tomorrow = TODAY + timedelta(days=1)

    def applied(answer: JourneyAnswer, on: Journey = journey) -> AppliedJudgement:
        assert invitation is not None
        return apply_to_invitation(
            on, invitation, Judgement(answer=answer), NOW, LIMITS, tomorrow
        )

    yes = applied(JourneyAnswer.NOW)
    assert yes.journey is not None
    assert yes.journey.steps[0].status == JourneyStepStatus.IN_PROGRESS
    assert yes.invitation is not None
    assert yes.invitation.state == CuriosityState.CLOSED

    not_now = applied(JourneyAnswer.NOT_NOW)
    assert not_now.journey == journey
    assert not_now.invitation is not None
    assert not_now.invitation.state == CuriosityState.WAITING
    assert not_now.invitation.not_before == tomorrow

    first_no = applied(JourneyAnswer.NO)
    assert first_no.journey is not None
    assert first_no.journey.status == JourneyStatus.PAUSED
    assert first_no.journey is not None
    assert applied(JourneyAnswer.NO, on=first_no.journey).journey is None

    once = applied(JourneyAnswer.BRUSHED_OFF)
    assert once.invitation is not None
    assert once.invitation.state == CuriosityState.WAITING
    twice = applied(
        JourneyAnswer.BRUSHED_OFF,
        on=apply_brush_off(journey, NOW, LIMITS.rest_after_brush_offs),
    )
    assert twice.journey is not None
    assert twice.journey.status == JourneyStatus.PAUSED
    assert twice.invitation is not None
    assert twice.invitation.state == CuriosityState.CLOSED

    unjudged = apply_to_invitation(journey, invitation, None, NOW, LIMITS, tomorrow)
    assert unjudged.invitation is not None
    assert unjudged.invitation.state == CuriosityState.WAITING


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


def test_a_second_brush_off_on_an_ask_once_more_invitation_closes_it() -> None:
    paused = apply_no(a_journey(), NOW, LIMITS.pause_after_no)
    assert paused is not None
    once = apply_brush_off(paused, NOW, LIMITS.rest_after_brush_offs)
    invitation = invitation_curiosity(once, supported(), NOW, ask_again=True)
    assert invitation is not None

    applied = apply_to_invitation(
        once,
        invitation,
        Judgement(JourneyAnswer.BRUSHED_OFF),
        NOW,
        LIMITS,
        TODAY + timedelta(days=1),
    )

    assert applied.journey is not None
    assert applied.journey.status == JourneyStatus.PAUSED
    assert applied.journey.pause_until == NOW + LIMITS.rest_after_brush_offs
    assert applied.invitation is not None
    assert applied.invitation.state == CuriosityState.CLOSED
