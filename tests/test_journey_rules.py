from dataclasses import replace
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest

from companion.core.journey_rules import (
    STEPS_BY_STAGE,
    JourneyLimits,
    OfferedStep,
    accept_invitation,
    apply_brush_off,
    apply_no,
    apply_user_raised,
    ask_for,
    finish_change,
    follow_up_step_of,
    hold_follow_up,
    is_due_to_invite_again,
    is_resting,
    is_started,
    is_woven_follow_up,
    may_start_another,
    new_journey,
    next_step,
    plan_follow_ups,
    raiser_for,
    reach_step,
    record_try,
    reopen_from,
    schedule_step,
    skip_links_when_alone,
    skip_step,
    start_step,
    step_terms_of,
    weekly_cap_reached,
    zeph_asks_this_week,
)
from companion.core.models import (
    Journey,
    JourneyAsk,
    JourneyAskRaiser,
    JourneyStage,
    JourneyStatus,
    JourneyStep,
    JourneyStepName,
    JourneyStepStatus,
    Tier,
)

NOW = datetime(2026, 12, 6, 12, 0, tzinfo=UTC)
USER_ID = uuid4()
LIMITS = JourneyLimits(
    active_at_once=2,
    asks_per_week=3,
    pause_after_no=timedelta(days=7),
    review_after=timedelta(days=14),
    rest_after_brush_offs=timedelta(days=3),
)
REST = LIMITS.rest_after_brush_offs


def reflect_journey() -> Journey:
    """A Reflect Journey just made with its invitation: every step pending."""
    return new_journey(USER_ID, uuid4(), JourneyStage.REFLECT, NOW)


def started(journey: Journey | None = None) -> Journey:
    """A Reflect Journey the User said yes to: Meaning in progress."""
    return accept_invitation(journey or reflect_journey(), NOW, None)


def new_act_journey() -> Journey:
    """An Act Journey just made: its first step in progress."""
    return new_journey(USER_ID, uuid4(), JourneyStage.ACT, NOW)


def started_act() -> Journey:
    """An Act Journey the User said yes to: Choose a change in progress."""
    return accept_invitation(new_act_journey(), NOW, None)


def step_named(journey: Journey, name: JourneyStepName) -> JourneyStep:
    """Find one step of a Journey by name."""
    return next(step for step in journey.steps if step.step == name)


def statuses(journey: Journey) -> list[JourneyStepStatus]:
    """List each step's status, in order."""
    return [step.status for step in journey.steps]


def test_steps_are_fixed_in_order_per_stage() -> None:
    assert STEPS_BY_STAGE[JourneyStage.REFLECT] == (
        JourneyStepName.MEANING,
        JourneyStepName.ORIGINS,
        JourneyStepName.COSTS_AND_GAINS,
        JourneyStepName.LINKS,
        JourneyStepName.WHAT_I_SEE_NOW,
    )
    assert STEPS_BY_STAGE[JourneyStage.ACT] == (
        JourneyStepName.CHOOSE_A_CHANGE,
        JourneyStepName.PICK_A_PRACTICE,
        JourneyStepName.PLAN,
        JourneyStepName.TRY_AND_FOLLOW_UP,
        JourneyStepName.REVIEW,
    )


def test_a_new_journey_has_every_step_pending_with_a_goal_and_is_not_started() -> None:
    journey = reflect_journey()

    assert journey.status == JourneyStatus.ACTIVE
    assert [step.step for step in journey.steps] == list(
        STEPS_BY_STAGE[JourneyStage.REFLECT]
    )
    assert all(step.goal for step in journey.steps)
    assert set(statuses(journey)) == {JourneyStepStatus.PENDING}
    assert not is_started(journey)
    assert next_step(journey) == journey.steps[0]


def test_saying_yes_starts_the_first_step() -> None:
    journey = started()

    assert is_started(journey)
    assert statuses(journey)[0] == JourneyStepStatus.IN_PROGRESS
    assert journey.steps[0].scheduled_at is None


def test_saying_yes_for_a_time_stores_the_time_on_the_step() -> None:
    thursday = NOW + timedelta(days=4)

    journey = accept_invitation(reflect_journey(), NOW, thursday)

    assert journey.steps[0].status == JourneyStepStatus.IN_PROGRESS
    assert journey.steps[0].scheduled_at == thursday


def test_reaching_a_step_moves_next_to_the_following_one_without_starting_it() -> None:
    journey = started()

    reached = reach_step(journey, journey.steps[0].id, NOW, "Sees it at work too")

    assert reached.steps[0].status == JourneyStepStatus.REACHED
    assert reached.steps[0].reached_at == NOW
    assert reached.steps[0].outcome == "Sees it at work too"
    assert reached.steps[1].status == JourneyStepStatus.PENDING
    assert next_step(reached) == reached.steps[1]


def test_a_step_reached_early_is_done_and_skipped_over_later() -> None:
    journey = started()
    costs = step_named(journey, JourneyStepName.COSTS_AND_GAINS)

    early = reach_step(journey, costs.id, NOW, None)
    meaning_done = reach_step(early, early.steps[0].id, NOW, None)
    origins_done = reach_step(meaning_done, meaning_done.steps[1].id, NOW, None)

    assert next_step(origins_done) == origins_done.steps[3]


def test_a_skipped_step_is_passed_over() -> None:
    journey = started()
    meaning_done = reach_step(journey, journey.steps[0].id, NOW, None)

    skipped = skip_step(meaning_done, meaning_done.steps[1].id, NOW)

    assert skipped.steps[1].status == JourneyStepStatus.SKIPPED
    assert next_step(skipped) == skipped.steps[2]


def test_the_journey_ends_once_every_step_is_reached_or_skipped() -> None:
    journey = started()
    for step in journey.steps[:-1]:
        journey = reach_step(journey, step.id, NOW, None)
    assert journey.status == JourneyStatus.ACTIVE

    ended = skip_step(journey, journey.steps[-1].id, NOW)

    assert ended.status == JourneyStatus.ENDED
    assert next_step(ended) is None


def test_starting_and_scheduling_a_step() -> None:
    journey = started()
    meaning_done = reach_step(journey, journey.steps[0].id, NOW, None)
    later = NOW + timedelta(days=2)

    origins = start_step(meaning_done, meaning_done.steps[1].id, NOW)
    scheduled = schedule_step(origins, origins.steps[1].id, later, NOW)

    assert origins.steps[1].status == JourneyStepStatus.IN_PROGRESS
    assert scheduled.steps[1].scheduled_at == later


def test_one_brush_off_counts_and_two_rest_the_journey_for_the_set_time() -> None:
    once = apply_brush_off(started(), NOW, REST)
    twice = apply_brush_off(once, NOW, REST)

    assert (once.status, once.brush_offs) == (JourneyStatus.ACTIVE, 1)
    assert (twice.status, twice.brush_offs) == (JourneyStatus.PAUSED, 2)
    assert twice.pause_until == NOW + timedelta(days=3)
    assert is_resting(twice, NOW + timedelta(days=2, hours=23))
    assert not is_resting(twice, NOW + timedelta(days=3))


def test_the_user_raising_it_resumes_a_journey_paused_by_brush_offs() -> None:
    paused = apply_brush_off(apply_brush_off(started(), NOW, REST), NOW, REST)

    resumed = apply_user_raised(paused, NOW)

    assert (resumed.status, resumed.brush_offs) == (JourneyStatus.ACTIVE, 0)
    assert resumed.pause_until is None


def test_the_user_raising_it_doesnt_lift_a_pause_after_a_no() -> None:
    paused = apply_no(started(), NOW, LIMITS.pause_after_no)
    assert paused is not None

    assert apply_user_raised(paused, NOW).status == JourneyStatus.PAUSED


def test_a_first_no_pauses_for_the_set_time_and_a_second_ends_it() -> None:
    first = apply_no(started(), NOW, LIMITS.pause_after_no)

    assert first is not None
    assert first.status == JourneyStatus.PAUSED
    assert first.no_count == 1
    assert first.pause_until == NOW + timedelta(days=7)
    assert is_resting(first, NOW + timedelta(days=6))
    assert not is_resting(first, NOW + timedelta(days=7))
    assert apply_no(first, NOW, LIMITS.pause_after_no) is None


def test_a_no_to_the_first_invitation_pauses_a_journey_not_yet_started() -> None:
    first = apply_no(reflect_journey(), NOW, LIMITS.pause_after_no)

    assert first is not None
    assert (first.status, first.no_count) == (JourneyStatus.PAUSED, 1)
    assert not is_started(first)


def rest_over(journey: Journey) -> Journey:
    """A Journey as the scheduler leaves it once its rest is over: active again."""
    return replace(
        journey,
        status=JourneyStatus.ACTIVE,
        pause_until=None,
        paused_at=None,
        brush_offs=0,
    )


def test_an_unstarted_reflect_journey_is_invited_again_once_its_rest_is_over() -> None:
    after_no = apply_no(reflect_journey(), NOW, LIMITS.pause_after_no)
    after_brush_offs = apply_brush_off(
        apply_brush_off(reflect_journey(), NOW, REST), NOW, REST
    )
    assert after_no is not None

    assert not is_due_to_invite_again(after_no)
    assert not is_due_to_invite_again(after_brush_offs)
    assert is_due_to_invite_again(rest_over(after_no))
    assert is_due_to_invite_again(rest_over(after_brush_offs))


def test_a_started_or_understand_journey_is_never_invited_again() -> None:
    understand = new_journey(USER_ID, uuid4(), JourneyStage.UNDERSTAND, NOW)

    assert not is_due_to_invite_again(started())
    assert not is_due_to_invite_again(understand)
    assert not is_due_to_invite_again(
        replace(reflect_journey(), status=JourneyStatus.ENDED)
    )


def test_saying_yes_when_asked_once_more_resumes_the_journey() -> None:
    paused = apply_no(started(), NOW, LIMITS.pause_after_no)
    assert paused is not None

    resumed = accept_invitation(paused, NOW + timedelta(days=31), None)

    assert resumed.status == JourneyStatus.ACTIVE
    assert resumed.pause_until is None
    assert resumed.no_count == 1
    assert resumed.steps[0].status == JourneyStepStatus.IN_PROGRESS


def test_only_started_active_journeys_count_toward_the_active_limit() -> None:
    one_started = started()
    invited = reflect_journey()
    paused = apply_no(started(), NOW, LIMITS.pause_after_no)
    assert paused is not None

    assert may_start_another([one_started, invited, paused], LIMITS.active_at_once)
    assert not may_start_another([one_started, started()], LIMITS.active_at_once)


def ask(
    days_ago: float, raised_by: JourneyAskRaiser, starts_journey: bool = True
) -> JourneyAsk:
    """A Journey Step raised some days ago."""
    return JourneyAsk(
        journey_step_id=uuid4(),
        conversation_id=uuid4(),
        asked_at=NOW - timedelta(days=days_ago),
        raised_by=raised_by,
        starts_journey=starts_journey,
    )


def test_the_weekly_cap_counts_only_starts_zeph_made_in_the_last_week() -> None:
    asks = [
        ask(1, JourneyAskRaiser.ZEPH),
        ask(2, JourneyAskRaiser.USER, starts_journey=False),
        ask(3, JourneyAskRaiser.FOLLOW_UP, starts_journey=False),
        ask(8, JourneyAskRaiser.ZEPH),
    ]
    invitations_raised = [NOW - timedelta(days=1), NOW - timedelta(days=9)]

    count = zeph_asks_this_week(asks, invitations_raised, NOW)

    assert count == 2
    assert not weekly_cap_reached(count, LIMITS.asks_per_week)
    assert weekly_cap_reached(3, LIMITS.asks_per_week)


def test_carrying_on_a_started_journey_doesnt_count_toward_the_cap() -> None:
    carrying_on = [
        ask(1, JourneyAskRaiser.ZEPH, starts_journey=False),
        ask(2, JourneyAskRaiser.ZEPH, starts_journey=False),
        ask(3, JourneyAskRaiser.FOLLOW_UP, starts_journey=False),
    ]

    assert zeph_asks_this_week(carrying_on, [], NOW) == 0


def test_an_ask_starts_a_journey_only_when_zeph_raises_its_first_step() -> None:
    understand = new_journey(USER_ID, uuid4(), JourneyStage.UNDERSTAND, NOW)
    explore = understand.steps[0]
    conversation_id = uuid4()

    first = ask_for(understand, explore, conversation_id, NOW, JourneyAskRaiser.ZEPH)
    carried_on = ask_for(
        start_step(understand, explore.id, NOW),
        explore,
        conversation_id,
        NOW,
        JourneyAskRaiser.ZEPH,
    )
    raised_by_them = ask_for(
        understand, explore, conversation_id, NOW, JourneyAskRaiser.USER
    )

    assert first.starts_journey
    assert not carried_on.starts_journey
    assert not raised_by_them.starts_journey


def offer(
    journeys: list[Journey],
    tier: Tier = Tier.ACT,
    struggling: bool = False,
    cap_reached: bool = False,
    check_ins_paused: bool = False,
) -> list[OfferedStep]:
    """The Act steps a Stage Planner reply may take, as the rules give them."""
    if struggling:
        return []
    return [
        terms
        for journey in journeys
        if (terms := step_terms_of(journey, tier, NOW, cap_reached, check_ins_paused))
    ]


def test_a_started_journeys_next_step_is_offered() -> None:
    journey = started_act()

    [offered] = offer([journey])

    assert offered.step == journey.steps[0]
    assert not offered.only_if_they_raise
    assert not offered.follow_up_due


def test_no_step_is_offered_while_the_user_is_struggling() -> None:
    assert offer([started_act()], struggling=True) == []


def test_a_journey_not_started_or_ended_or_paused_after_a_no_is_not_offered() -> None:
    paused = apply_no(started_act(), NOW, LIMITS.pause_after_no)
    assert paused is not None
    ended = replace(started_act(), status=JourneyStatus.ENDED)
    fresh = new_act_journey()
    not_started = replace(
        fresh,
        steps=tuple(
            replace(step, status=JourneyStepStatus.PENDING) for step in fresh.steps
        ),
    )

    assert offer([not_started, paused, ended]) == []


def test_a_journey_paused_by_brush_offs_is_offered_only_if_they_raise_it() -> None:
    paused = apply_brush_off(apply_brush_off(started_act(), NOW, REST), NOW, REST)

    [offered] = offer([paused])

    assert offered.only_if_they_raise


def test_over_the_weekly_cap_steps_are_offered_only_if_they_raise_them() -> None:
    [offered] = offer([started_act()], cap_reached=True)

    assert offered.only_if_they_raise


def test_an_agreed_time_that_has_come_is_offered_even_over_the_cap() -> None:
    due = accept_invitation(new_act_journey(), NOW, NOW - timedelta(minutes=5))

    [offered] = offer([due], cap_reached=True)

    assert offered.follow_up_due
    assert not offered.only_if_they_raise


def test_a_step_whose_agreed_time_hasnt_come_is_offered_only_if_they_raise_it() -> None:
    later_at = NOW + timedelta(days=1)
    later = accept_invitation(new_act_journey(), NOW, later_at)

    [offered] = offer([later])

    assert offered.only_if_they_raise
    assert not offered.follow_up_due
    assert offered.upcoming_at == later_at


def test_a_follow_up_held_in_a_pause_is_offered_to_ask_for_a_new_time() -> None:
    due = accept_invitation(new_act_journey(), NOW, NOW - timedelta(hours=2))
    held = hold_follow_up(due, due.steps[0].id, NOW)

    [offered] = offer([held], cap_reached=True)

    assert offered.follow_up_due
    assert offered.ask_new_time
    assert not offered.only_if_they_raise


def test_no_step_above_the_users_tier_is_offered() -> None:
    assert offer([started_act()], tier=Tier.UNDERSTAND) == []
    assert offer([started_act()], tier=Tier.REFLECT) == []
    [offered] = offer([started_act()], tier=Tier.ACT)
    assert offered.step.step == JourneyStepName.CHOOSE_A_CHANGE


def test_every_act_step_is_offered_in_turn() -> None:
    journey = started_act()
    offered_names = []
    for step in journey.steps:
        [offered] = offer([journey])
        offered_names.append(offered.step.step)
        journey = reach_step(journey, step.id, NOW, "said")

    assert offered_names == list(STEPS_BY_STAGE[JourneyStage.ACT])


def test_reaching_what_i_see_now_ends_the_journey_and_skips_the_steps_left() -> None:
    journey = started()
    last = step_named(journey, JourneyStepName.WHAT_I_SEE_NOW)

    done = reach_step(journey, last.id, NOW, "I see it now")

    assert done.status == JourneyStatus.ENDED
    assert statuses(done) == [
        JourneyStepStatus.SKIPPED,
        JourneyStepStatus.SKIPPED,
        JourneyStepStatus.SKIPPED,
        JourneyStepStatus.SKIPPED,
        JourneyStepStatus.REACHED,
    ]


def at_links() -> Journey:
    """A Reflect Journey whose next step is Links."""
    journey = started()
    for step in journey.steps[:3]:
        journey = reach_step(journey, step.id, NOW, None)
    return journey


def test_links_is_skipped_when_the_user_has_no_other_recognised_formulation() -> None:
    journey = at_links()

    alone = skip_links_when_alone(journey, has_other_recognised=False, now=NOW)
    with_others = skip_links_when_alone(journey, has_other_recognised=True, now=NOW)

    assert step_named(alone, JourneyStepName.LINKS).status == JourneyStepStatus.SKIPPED
    assert next_step(alone) == step_named(alone, JourneyStepName.WHAT_I_SEE_NOW)
    assert with_others == journey


def test_links_is_only_skipped_once_it_is_the_next_step() -> None:
    journey = started()

    assert skip_links_when_alone(journey, has_other_recognised=False, now=NOW) == (
        journey
    )


def offered_step(
    updated_days_ago: float, scheduled_minutes_ago: float | None = None
) -> OfferedStep:
    """An offered step that last changed some days ago."""
    journey = started()
    step = replace(
        journey.steps[0],
        updated_at=NOW - timedelta(days=updated_days_ago),
        scheduled_at=(
            NOW - timedelta(minutes=scheduled_minutes_ago)
            if scheduled_minutes_ago is not None
            else None
        ),
    )
    return OfferedStep(
        journey=journey,
        step=step,
        only_if_they_raise=False,
        follow_up_due=scheduled_minutes_ago is not None,
    )


@pytest.mark.parametrize(
    ("follow_up_due", "raised_by_user", "expected"),
    [
        (False, False, JourneyAskRaiser.ZEPH),
        (False, True, JourneyAskRaiser.USER),
        (True, False, JourneyAskRaiser.FOLLOW_UP),
        (True, True, JourneyAskRaiser.USER),
    ],
)
def test_who_raised_a_step_decides_whether_it_counts_toward_the_cap(
    follow_up_due: bool, raised_by_user: bool, expected: JourneyAskRaiser
) -> None:
    offered = replace(offered_step(0), follow_up_due=follow_up_due)

    assert raiser_for(offered, raised_by_user) == expected


def test_taking_a_step_at_its_agreed_time_uses_the_time_up() -> None:
    due = accept_invitation(new_act_journey(), NOW, NOW - timedelta(minutes=5))

    taken = start_step(due, due.steps[0].id, NOW)

    assert taken.steps[0].scheduled_at is None
    [offered] = offer([taken], cap_reached=True)
    assert not offered.follow_up_due
    assert offered.only_if_they_raise


def test_during_a_check_in_pause_a_time_come_asks_for_a_new_time_not_woven_in() -> None:
    due = accept_invitation(new_act_journey(), NOW, NOW - timedelta(minutes=5))

    [offered] = offer([due], check_ins_paused=True)

    assert offered.follow_up_due
    assert offered.ask_new_time
    assert not is_woven_follow_up(offered, raised_by_user=False)


def test_taking_a_step_before_its_agreed_time_keeps_the_time() -> None:
    later_at = NOW + timedelta(days=1)
    later = accept_invitation(reflect_journey(), NOW, later_at)

    taken = start_step(later, later.steps[0].id, NOW)

    assert taken.steps[0].scheduled_at == later_at


def test_taking_or_rescheduling_a_held_step_clears_the_hold_and_retry() -> None:
    due = accept_invitation(reflect_journey(), NOW, NOW - timedelta(hours=2))
    step_id = due.steps[0].id
    held = replace(
        hold_follow_up(due, step_id, NOW),
        steps=tuple(
            replace(step, follow_up_retry_at=NOW) if step.id == step_id else step
            for step in hold_follow_up(due, step_id, NOW).steps
        ),
    )
    new_time = NOW + timedelta(days=2)

    for changed in (
        start_step(held, step_id, NOW),
        schedule_step(held, step_id, new_time, NOW),
    ):
        assert not changed.steps[0].follow_up_held
        assert changed.steps[0].follow_up_retry_at is None
    assert schedule_step(held, step_id, new_time, NOW).steps[0].scheduled_at == (
        new_time
    )


@pytest.mark.parametrize(
    ("follow_up_due", "ask_new_time", "raised_by_user", "expected"),
    [
        (True, False, False, True),
        (True, False, True, False),
        (True, True, False, False),
        (False, False, False, False),
    ],
)
def test_only_a_follow_up_zeph_brings_up_at_its_time_counts_as_woven_in(
    follow_up_due: bool, ask_new_time: bool, raised_by_user: bool, expected: bool
) -> None:
    offered = replace(
        offered_step(0), follow_up_due=follow_up_due, ask_new_time=ask_new_time
    )

    assert is_woven_follow_up(offered, raised_by_user) == expected


def test_brush_offs_count_per_step_and_clear_when_a_step_is_reached() -> None:
    once = apply_brush_off(started(), NOW, REST)

    reached = reach_step(once, once.steps[0].id, NOW, None)

    assert reached.brush_offs == 0
    assert apply_brush_off(reached, NOW, REST).status == JourneyStatus.ACTIVE


def act_journey() -> Journey:
    """An Act Journey the User said yes to: Choose a change in progress."""
    return accept_invitation(
        new_journey(USER_ID, uuid4(), JourneyStage.ACT, NOW), NOW, None
    )


def at_plan(journey: Journey | None = None) -> Journey:
    """An Act Journey with Choose a change and Pick a practice reached."""
    journey = journey or act_journey()
    for name in (JourneyStepName.CHOOSE_A_CHANGE, JourneyStepName.PICK_A_PRACTICE):
        journey = reach_step(journey, step_named(journey, name).id, NOW, "said")
    return journey


REVIEW_AT = NOW + timedelta(days=14)


def test_a_plan_schedules_the_first_try_to_come_and_the_review() -> None:
    past, first, second = (
        NOW - timedelta(hours=1),
        NOW + timedelta(days=1),
        NOW + timedelta(days=3),
    )

    planned = plan_follow_ups(at_plan(), (second, past, first), REVIEW_AT, NOW)

    assert step_named(planned, JourneyStepName.PLAN).status == (
        JourneyStepStatus.REACHED
    )
    trying = step_named(planned, JourneyStepName.TRY_AND_FOLLOW_UP)
    assert (trying.status, trying.scheduled_at) == (
        JourneyStepStatus.IN_PROGRESS,
        first,
    )
    review = step_named(planned, JourneyStepName.REVIEW)
    assert (review.status, review.scheduled_at) == (
        JourneyStepStatus.PENDING,
        REVIEW_AT,
    )
    assert planned.status == JourneyStatus.ACTIVE


def test_a_plan_with_no_time_to_come_leaves_the_try_for_an_opening() -> None:
    planned = plan_follow_ups(at_plan(), (), REVIEW_AT, NOW)

    trying = step_named(planned, JourneyStepName.TRY_AND_FOLLOW_UP)
    assert (trying.status, trying.scheduled_at) == (JourneyStepStatus.PENDING, None)
    assert step_named(planned, JourneyStepName.REVIEW).scheduled_at == REVIEW_AT


def test_a_try_moves_on_to_the_next_time_before_the_review() -> None:
    first, second = NOW + timedelta(days=1), NOW + timedelta(days=3)
    planned = plan_follow_ups(
        at_plan(), (first, second, REVIEW_AT + timedelta(days=1)), REVIEW_AT, NOW
    )
    after_first = first + timedelta(minutes=30)

    tried = record_try(planned, (first, second), REVIEW_AT, after_first)

    trying = step_named(tried, JourneyStepName.TRY_AND_FOLLOW_UP)
    assert (trying.status, trying.scheduled_at) == (
        JourneyStepStatus.IN_PROGRESS,
        second,
    )


def test_the_last_try_reaches_the_step_and_the_review_waits_for_its_time() -> None:
    first = NOW + timedelta(days=1)
    planned = plan_follow_ups(at_plan(), (first,), REVIEW_AT, NOW)

    tried = record_try(planned, (first,), REVIEW_AT, first + timedelta(hours=1))

    assert step_named(tried, JourneyStepName.TRY_AND_FOLLOW_UP).status == (
        JourneyStepStatus.REACHED
    )
    assert next_step(tried) == step_named(tried, JourneyStepName.REVIEW)
    [offered] = offer([tried], tier=Tier.ACT)
    assert offered.upcoming_at == REVIEW_AT
    assert follow_up_step_of(tried, Tier.ACT, REVIEW_AT) == step_named(
        tried, JourneyStepName.REVIEW
    )


@pytest.mark.parametrize(
    ("back_to", "reopened"),
    [
        (
            JourneyStepName.PLAN,
            [
                JourneyStepName.PLAN,
                JourneyStepName.TRY_AND_FOLLOW_UP,
                JourneyStepName.REVIEW,
            ],
        ),
        (
            JourneyStepName.PICK_A_PRACTICE,
            [
                JourneyStepName.PICK_A_PRACTICE,
                JourneyStepName.PLAN,
                JourneyStepName.TRY_AND_FOLLOW_UP,
                JourneyStepName.REVIEW,
            ],
        ),
    ],
)
def test_going_back_reopens_that_step_and_every_later_one(
    back_to: JourneyStepName, reopened: list[JourneyStepName]
) -> None:
    first = NOW + timedelta(days=1)
    tried = record_try(
        plan_follow_ups(at_plan(), (first,), REVIEW_AT, NOW),
        (first,),
        REVIEW_AT,
        first,
    )
    review = start_step(tried, step_named(tried, JourneyStepName.REVIEW).id, REVIEW_AT)

    back = reopen_from(review, back_to, REVIEW_AT)

    assert back.status == JourneyStatus.ACTIVE
    assert [
        step.step for step in back.steps if step.status == JourneyStepStatus.PENDING
    ] == reopened
    assert all(
        step.scheduled_at is None and step.outcome is None and step.reached_at is None
        for step in back.steps
        if step.step in reopened
    )
    assert next_step(back) == step_named(back, back_to)


def test_part_of_life_ends_the_journey_even_with_a_step_left_open() -> None:
    planned = plan_follow_ups(at_plan(), (NOW + timedelta(days=1),), REVIEW_AT, NOW)

    done = finish_change(planned, NOW)

    assert done.status == JourneyStatus.ENDED
    assert step_named(done, JourneyStepName.REVIEW).status == (
        JourneyStepStatus.REACHED
    )
    assert step_named(done, JourneyStepName.TRY_AND_FOLLOW_UP).status == (
        JourneyStepStatus.SKIPPED
    )
