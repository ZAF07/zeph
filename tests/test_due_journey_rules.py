from dataclasses import replace
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from companion.core.act_planner import act_reply_brief
from companion.core.direction_rules import (
    AWAITS_INVITATION_NOTE,
    DUE_NOTE,
    DueFacts,
    ListingFacts,
    describe_listed_journey,
    due_journey,
    journeys_to_list,
    mark_due,
    reached_natural_stop,
)
from companion.core.journey_rules import (
    apply_brush_off,
    apply_no,
    counts_toward_active,
    end_journey,
    is_paused_by_no,
    may_start_another,
    new_journey,
    reach_step,
    rest_until,
    schedule_step,
    start_step,
)
from companion.core.models import (
    Direction,
    DirectionRecord,
    Journey,
    JourneyStage,
    JourneyStepName,
    MoodIntensity,
    Move,
    StagePlan,
    StagePlanForm,
    Tier,
    Understanding,
    UnderstandingForm,
)
from companion.core.reflect_planner import reflect_reply_brief
from companion.core.stage_planner import (
    INVITATION_BRIEF_LINE,
    RE_ANCHOR_NOTE,
    re_anchor_note,
)
from companion.core.understand_planner import reflect_journey_to_offer
from tests.test_formulation_rules import SUPPORTED
from tests.test_formulation_rules import formulation as formulation_fixture

NOW = datetime(2026, 12, 10, 12, 0, tzinfo=UTC)
REST = timedelta(days=3)
USER_ID = uuid4()
ROOMY = 5


def journey(
    stage: JourneyStage, made_days_ago: int = 0, started: bool = False
) -> Journey:
    """A Journey of the stage, made some days ago, its first step started or not."""
    made_at = NOW - timedelta(days=made_days_ago)
    made = new_journey(USER_ID, uuid4(), stage, made_at)
    return start_step(made, made.steps[0].id, made_at) if started else made


def due(
    journeys: list[Journey],
    supporting: dict[UUID, int] | None = None,
    tier: Tier = Tier.ACT,
    active_at_once: int = ROOMY,
    natural_stop: bool = False,
    faded: frozenset[UUID] = frozenset(),
) -> UUID | None:
    """The Due Journey, from the Journeys the Director may pick."""
    listed = journeys_to_list(
        journeys,
        ListingFacts(names={}),
        tier,
        NOW,
        False,
        None,
    )
    return due_journey(
        journeys,
        listed,
        DueFacts(
            supporting or {},
            active_at_once,
            natural_stop,
            faded_journey_ids=faded,
        ),
        NOW,
    )


def test_an_unstarted_understand_journey_whose_pattern_faded_is_never_due() -> None:
    faded = journey(JourneyStage.UNDERSTAND, made_days_ago=9)
    current = journey(JourneyStage.UNDERSTAND, made_days_ago=1)

    assert (
        due([faded, current], {faded.id: 9, current.id: 2}, faded=frozenset({faded.id}))
        == current.id
    )
    assert due([faded], {faded.id: 9}, faded=frozenset({faded.id})) is None


def test_a_started_journey_whose_pattern_faded_is_still_carried_on() -> None:
    started = journey(JourneyStage.UNDERSTAND, made_days_ago=9, started=True)

    assert due([started], faded=frozenset({started.id})) == started.id


def test_carrying_on_comes_before_a_waiting_invitation_and_understand() -> None:
    understand = journey(JourneyStage.UNDERSTAND, made_days_ago=9)
    invited = journey(JourneyStage.REFLECT, made_days_ago=8)
    carrying_on = journey(JourneyStage.ACT, made_days_ago=1, started=True)

    assert due([understand, invited, carrying_on], {understand.id: 9}) == carrying_on.id


def test_a_waiting_invitation_comes_before_an_unstarted_understand_journey() -> None:
    understand = journey(JourneyStage.UNDERSTAND, made_days_ago=9)
    reflect = journey(JourneyStage.REFLECT, made_days_ago=1)
    act = journey(JourneyStage.ACT, made_days_ago=2)

    assert due([understand, reflect], {understand.id: 9}) == reflect.id
    assert due([understand, reflect, act], {understand.id: 9}) == act.id


def test_understand_goes_by_most_supporting_observations_then_oldest() -> None:
    fewer = journey(JourneyStage.UNDERSTAND, made_days_ago=5)
    most_newer = journey(JourneyStage.UNDERSTAND, made_days_ago=1)
    most_older = journey(JourneyStage.UNDERSTAND, made_days_ago=2)

    assert (
        due(
            [fewer, most_newer, most_older],
            {fewer.id: 2, most_newer.id: 4, most_older.id: 4},
        )
        == most_older.id
    )


def test_a_started_understand_journey_is_carried_on_before_an_unstarted_one() -> None:
    unstarted = journey(JourneyStage.UNDERSTAND, made_days_ago=5)
    started = journey(JourneyStage.UNDERSTAND, made_days_ago=1, started=True)

    assert due([unstarted, started], {unstarted.id: 9}) == started.id


def test_a_journey_above_the_tier_is_never_due() -> None:
    reflect = journey(JourneyStage.REFLECT, started=True)

    assert due([reflect], tier=Tier.UNDERSTAND) is None


def test_an_ended_or_declined_journey_is_never_due() -> None:
    ended = end_journey(journey(JourneyStage.REFLECT, started=True), NOW)
    declined = apply_no(
        journey(JourneyStage.UNDERSTAND, started=True), NOW, timedelta(days=7)
    )
    assert declined is not None

    assert due([ended, declined]) is None


def test_a_paused_journey_is_never_due() -> None:
    resting = journey(JourneyStage.REFLECT, started=True)
    resting = apply_brush_off(apply_brush_off(resting, NOW, REST), NOW, REST)

    assert due([resting]) is None


def test_a_reflect_journey_resting_until_tomorrow_after_not_now_is_not_due() -> None:
    resting = rest_until(journey(JourneyStage.REFLECT), NOW + timedelta(hours=9), NOW)

    assert due([resting]) is None


def test_a_journey_waiting_for_an_agreed_time_to_come_is_not_due() -> None:
    later = journey(JourneyStage.REFLECT, started=True)
    later = schedule_step(later, later.steps[0].id, NOW + timedelta(days=1), NOW)
    understand = journey(JourneyStage.UNDERSTAND)

    assert due([later, understand]) == understand.id


def test_an_agreed_follow_up_time_that_came_wins_so_none_is_due() -> None:
    come = journey(JourneyStage.REFLECT, started=True)
    come = schedule_step(come, come.steps[0].id, NOW - timedelta(minutes=5), NOW)

    assert due([come, journey(JourneyStage.UNDERSTAND)]) is None


def test_no_unstarted_journey_is_due_while_the_active_limit_is_full() -> None:
    started_understand = journey(JourneyStage.UNDERSTAND, started=True)
    unstarted = journey(JourneyStage.UNDERSTAND)
    invited = journey(JourneyStage.REFLECT)

    assert (
        due(
            [unstarted, invited, started_understand],
            {unstarted.id: 9},
            active_at_once=1,
        )
        == started_understand.id
    )
    assert due([unstarted, invited], active_at_once=0) is None


def test_started_understand_journeys_count_toward_the_active_limit() -> None:
    started = journey(JourneyStage.UNDERSTAND, started=True)

    assert counts_toward_active(started)
    assert not may_start_another([started], active_at_once=1)


def test_resting_journeys_do_not_count_toward_the_active_limit() -> None:
    resting = journey(JourneyStage.UNDERSTAND, started=True)
    resting = apply_brush_off(apply_brush_off(resting, NOW, REST), NOW, REST)
    unstarted = journey(JourneyStage.UNDERSTAND)

    assert not counts_toward_active(resting)
    assert due([resting, unstarted], active_at_once=1) == unstarted.id


def test_no_journey_is_due_after_a_natural_stop_in_the_conversation() -> None:
    assert due([journey(JourneyStage.UNDERSTAND)], natural_stop=True) is None


def test_a_waiting_invitation_is_marked_due_for_the_director() -> None:
    invited = journey(JourneyStage.REFLECT)
    listed = journeys_to_list(
        [invited], ListingFacts(names={}), Tier.ACT, NOW, False, None
    )

    [item] = mark_due(listed, invited.id)

    assert item.due and item.awaits_invitation
    assert describe_listed_journey(item).endswith(
        f"active, {AWAITS_INVITATION_NOTE}, {DUE_NOTE}."
    )


def test_the_due_journey_is_marked_and_described_for_the_director() -> None:
    understand = journey(JourneyStage.UNDERSTAND)
    other = journey(JourneyStage.UNDERSTAND)
    listed = journeys_to_list(
        [understand, other], ListingFacts(names={}), Tier.ACT, NOW, False, None
    )

    first, second = mark_due(listed, understand.id)

    assert first.due and not second.due
    assert describe_listed_journey(first).endswith(f"active, {DUE_NOTE}.")
    assert DUE_NOTE not in describe_listed_journey(second)


def direction_record(
    journey_id: UUID | None,
    made_at: datetime,
    drift_count: int = 0,
    drifted: bool = False,
) -> DirectionRecord:
    """A Direction record in this Conversation, on a Journey or Casual."""
    return DirectionRecord(
        id=uuid4(),
        user_id=USER_ID,
        conversation_id=uuid4(),
        message_id=uuid4(),
        direction=Direction.REFLECT if journey_id else Direction.CASUAL,
        journey_id=journey_id,
        reason="Earlier reason.",
        turns_held=1,
        drift_count=drift_count,
        asked_director=True,
        made_at=made_at,
        drifted=drifted,
    )


def test_a_step_reached_after_the_journey_was_picked_is_a_natural_stop() -> None:
    worked = journey(JourneyStage.REFLECT, started=True)
    picked_at = NOW - timedelta(minutes=10)
    reached = reach_step(worked, worked.steps[0].id, NOW, "it keeps the peace")

    assert reached_natural_stop(
        [reached],
        [
            direction_record(None, picked_at - timedelta(minutes=5)),
            direction_record(worked.id, picked_at),
        ],
        limit=2,
    )


def test_a_step_reached_before_the_conversation_is_no_natural_stop() -> None:
    worked = journey(JourneyStage.REFLECT, started=True)
    reached = reach_step(
        worked, worked.steps[0].id, NOW - timedelta(days=1), "it keeps the peace"
    )

    assert not reached_natural_stop(
        [reached], [direction_record(worked.id, NOW)], limit=2
    )


def test_going_casual_after_the_ask_to_go_on_is_a_natural_stop() -> None:
    worked = journey(JourneyStage.REFLECT, started=True)
    asked = direction_record(worked.id, NOW, drift_count=3, drifted=True)
    later = NOW + timedelta(minutes=1)

    assert reached_natural_stop(
        [worked], [asked, direction_record(None, later)], limit=2
    )
    assert not reached_natural_stop([worked], [asked], limit=2)
    assert not reached_natural_stop(
        [worked], [asked, direction_record(worked.id, later)], limit=2
    )
    assert not reached_natural_stop(
        [worked],
        [
            direction_record(worked.id, NOW, drift_count=1, drifted=True),
            direction_record(None, later),
        ],
        limit=2,
    )


def test_a_step_code_reached_with_no_words_of_theirs_is_no_natural_stop() -> None:
    worked = journey(JourneyStage.UNDERSTAND)
    reached = reach_step(worked, worked.steps[0].id, NOW, None)

    assert not reached_natural_stop(
        [reached], [direction_record(worked.id, NOW - timedelta(minutes=1))], limit=2
    )


def plan_in(conversation_id: UUID, journey_id: UUID) -> StagePlan:
    """A Stage Planner form for a Journey, saved in a Conversation."""
    return StagePlan(
        id=uuid4(),
        user_id=USER_ID,
        journey_id=journey_id,
        conversation_id=conversation_id,
        message_id=uuid4(),
        step=JourneyStepName.MEANING,
        form=StagePlanForm(step_aim="Ask what it means to them."),
        made_at=NOW,
    )


def test_a_started_journey_first_planned_in_this_conversation_re_anchors() -> None:
    started = journey(JourneyStage.REFLECT, started=True)
    this_conversation = uuid4()

    assert (
        re_anchor_note(started, [plan_in(uuid4(), started.id)], this_conversation)
        == RE_ANCHOR_NOTE
    )
    assert (
        re_anchor_note(
            started, [plan_in(this_conversation, started.id)], this_conversation
        )
        is None
    )
    assert re_anchor_note(journey(JourneyStage.REFLECT), [], this_conversation) is None


def test_the_act_brief_carries_the_re_anchor_note() -> None:
    form = StagePlanForm(step_aim="Ask which change they want to try.")
    understanding = Understanding(
        id=uuid4(),
        user_id=USER_ID,
        conversation_id=uuid4(),
        message_id=uuid4(),
        form=UnderstandingForm(
            mood="calm", intensity=MoodIntensity.LOW, cause_known=True, means="hi"
        ),
        made_at=NOW,
    )

    with_note = act_reply_brief(
        "Saying yes first",
        JourneyStepName.CHOOSE_A_CHANGE,
        form,
        None,
        [],
        understanding,
        RE_ANCHOR_NOTE,
    )
    without = act_reply_brief(
        "Saying yes first",
        JourneyStepName.CHOOSE_A_CHANGE,
        form,
        None,
        [],
        understanding,
    )

    assert RE_ANCHOR_NOTE in with_note.aim
    assert RE_ANCHOR_NOTE not in without.aim


def test_an_invitation_brief_makes_no_move_so_the_invitation_is_its_question() -> None:
    move = Move(
        id=uuid4(),
        name="Get curious",
        when_it_fits="When they say little.",
        how_to_do_it="Ask one short, light question.",
        sort_order=1,
        needed_feature=None,
        asks_a_question=True,
    )
    form = StagePlanForm(step_aim="Invite them, now or later.", lead_move=move.name)
    understanding = Understanding(
        id=uuid4(),
        user_id=USER_ID,
        conversation_id=uuid4(),
        message_id=uuid4(),
        form=UnderstandingForm(
            mood="", intensity=MoodIntensity.LOW, cause_known=False, means="haha yeah"
        ),
        made_at=NOW,
    )
    formulation = formulation_fixture(status=SUPPORTED)

    reflect = reflect_reply_brief(
        "Saying yes",
        JourneyStepName.MEANING,
        form,
        formulation,
        [move],
        understanding,
        inviting=True,
    )
    act = act_reply_brief(
        "Saying yes",
        JourneyStepName.CHOOSE_A_CHANGE,
        form,
        formulation,
        [move],
        understanding,
        inviting=True,
    )
    on_the_step = reflect_reply_brief(
        "Saying yes",
        JourneyStepName.MEANING,
        form,
        formulation,
        [move],
        understanding,
    )

    for brief in (reflect, act):
        assert INVITATION_BRIEF_LINE in brief.aim
        assert brief.lead_move is None
    assert INVITATION_BRIEF_LINE not in on_the_step.aim
    assert on_the_step.lead_move == move


def test_a_rest_after_not_now_is_listed_as_resting_but_never_due() -> None:
    resting = rest_until(journey(JourneyStage.REFLECT), NOW + timedelta(hours=9), NOW)
    after_no = apply_no(journey(JourneyStage.REFLECT), NOW, timedelta(days=7))
    assert after_no is not None

    [item] = journeys_to_list(
        [resting, after_no], ListingFacts(names={}), Tier.ACT, NOW, False, None
    )

    assert item.journey_id == resting.id
    assert "resting, only if they raise it" in describe_listed_journey(item)
    assert not is_paused_by_no(resting)
    assert due([resting]) is None


def test_the_recognition_summary_offers_reflect_only_within_the_journey_rules() -> None:
    reflect = journey(JourneyStage.REFLECT)
    assert reflect.formulation_id is not None
    formulation = replace(
        formulation_fixture(status=SUPPORTED), id=reflect.formulation_id
    )
    on_it = journey(JourneyStage.ACT, started=True)

    def offered(
        tier: Tier = Tier.REFLECT,
        cap_reached: bool = False,
        others: tuple[Journey, ...] = (),
    ) -> Journey | None:
        return reflect_journey_to_offer(
            [reflect, *others], formulation, tier, 1, cap_reached
        )

    assert offered() == reflect
    assert offered(tier=Tier.UNDERSTAND) is None
    assert offered(cap_reached=True) is None
    assert offered(others=(on_it,)) is None


def test_with_the_weekly_cap_reached_a_started_journey_is_still_listed() -> None:
    carrying_on = journey(JourneyStage.UNDERSTAND, started=True)
    not_started = journey(JourneyStage.UNDERSTAND)

    listed = journeys_to_list(
        [carrying_on, not_started], ListingFacts(names={}), Tier.ACT, NOW, True, None
    )

    assert [item.journey_id for item in listed] == [carrying_on.id]
