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
    OfferedStep,
    accept_invitation,
    apply_brush_off,
    apply_no,
    new_journey,
)
from companion.core.journeys import (
    JourneySteps,
    PlannedInvitation,
    apply_taken_step,
    invitation_curiosity,
    plan_invitation,
    read_taken_step,
)
from companion.core.models import (
    CasualPlanForm,
    Curiosity,
    CuriosityAim,
    CuriosityState,
    Formulation,
    Journey,
    JourneyStage,
    JourneyStatus,
    JourneyStepStatus,
    LearningAimPurpose,
    TakenJourneyStep,
    Tier,
)
from tests.test_formulation_rules import EXPLORING, SUPPORTED, formulation

NOW = datetime(2026, 12, 6, 12, 0, tzinfo=UTC)
TODAY = NOW.date()
LIMITS = JourneyLimits(
    active_at_once=1,
    asks_per_week=3,
    pause_after_no=timedelta(days=30),
    review_after=timedelta(days=14),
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


def test_a_journey_whose_pause_after_a_no_ended_is_asked_about_once_more() -> None:
    the_formulation = supported()
    journey = new_journey(
        the_formulation.user_id, the_formulation.id, JourneyStage.REFLECT, NOW
    )
    paused = apply_no(journey, NOW - timedelta(days=31), LIMITS.pause_after_no)
    assert paused is not None

    planned = plan(the_formulation=the_formulation, journeys=[paused])

    assert planned is not None
    assert not planned.is_new_journey
    assert "Ask once more" in planned.curiosity.question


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
    twice = applied(JourneyAnswer.BRUSHED_OFF, on=apply_brush_off(journey, NOW))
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


def steps_offering(journey: Journey) -> JourneySteps:
    """The Journey steps shown to a Casual Plan: one, not held back."""
    offered = OfferedStep(
        journey=journey,
        step=journey.steps[0],
        only_if_they_raise=False,
        follow_up_due=False,
    )
    return JourneySteps(offered={1: offered}, descriptions={1: ""})


def test_the_form_keeps_only_a_step_it_was_shown_and_makes_it_the_learning_aim() -> (
    None
):
    journey = accept_invitation(a_journey(), NOW, None)
    steps = steps_offering(journey)

    taken = read_taken_step({"number": 1, "raised_by_user": False}, steps)
    assert taken == TakenJourneyStep(journey.steps[0].id, raised_by_user=False)
    assert read_taken_step({"number": 2}, steps) is None
    assert read_taken_step({"number": True}, steps) is None
    assert read_taken_step("1", steps) is None

    form = apply_taken_step(
        CasualPlanForm(need="Just chatting", journey_step=taken), steps
    )
    assert form.learning_aim is not None
    assert form.learning_aim.purpose == LearningAimPurpose.JOURNEY
    assert form.learning_aim.journey_step_id == journey.steps[0].id
    assert form.learning_aim.aim == journey.steps[0].goal


def test_a_step_offered_only_if_they_raise_it_is_dropped_when_zeph_raises_it() -> None:
    journey = accept_invitation(a_journey(), NOW, None)
    steps = steps_offering(journey)
    held = JourneySteps(
        offered={1: replace(steps.offered[1], only_if_they_raise=True)},
        descriptions=steps.descriptions,
    )
    taken = TakenJourneyStep(journey.steps[0].id, raised_by_user=False)

    form = apply_taken_step(
        CasualPlanForm(need="Just chatting", journey_step=taken), held
    )

    assert form.journey_step is None
    assert form.learning_aim is None


def test_a_second_brush_off_on_an_ask_once_more_invitation_closes_it() -> None:
    paused = apply_no(a_journey(), NOW, LIMITS.pause_after_no)
    assert paused is not None
    once = apply_brush_off(paused, NOW)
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
    assert applied.journey.pause_until is None
    assert applied.invitation is not None
    assert applied.invitation.state == CuriosityState.CLOSED
