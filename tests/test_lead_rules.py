"""The plain Lead rules (moment-to-journey issue 05)."""

from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

import pytest

from companion.core.curiosities import due_curiosities
from companion.core.direction_rules import (
    DirectionChoice,
    ListedJourney,
    hold_for_lead,
)
from companion.core.leads import (
    LEAD_ASKED_FOR_CASUAL_PLANNER,
    LEAD_CLOSED_FOR_CASUAL_PLANNER,
    LEAD_FIRST_REASON,
    LEAD_FROM_EARLIER_CHAT,
    LEAD_MAY_STILL_WAIT,
    LEAD_MUST_BE_ASKED_NOW,
    LEAD_WAITS_FOR_PROMISED_TOPIC,
    ChatLead,
    chat_lead,
    describe_lead_for_casual_planner,
    describe_lead_for_director,
    describe_lead_for_stage_planner,
    held_back_without_reason,
    lead_to_raise,
    read_lead_choice,
    settle_lead,
    settle_raised_lead,
)
from companion.core.learning_aims import format_learning_aim, read_learning_aim
from companion.core.models import (
    CasualPlan,
    CasualPlanForm,
    Curiosity,
    CuriosityAim,
    CuriosityPurpose,
    CuriositySensitivity,
    CuriosityState,
    Direction,
    JourneyStage,
    JourneyStatus,
    JourneyStepName,
    LeadChoice,
    LearningAim,
    LearningAimPurpose,
    LearningAimSource,
    LearningAimStatus,
    NotNowReason,
    StagePlanForm,
    ThreadReaction,
)
from companion.core.stage_planner import valid_not_now_reason
from tests.test_due_curiosity_weight import CURIOSITIES_ON, USER
from tests.test_reply_tools import snapshot_for

NOW = datetime(2026, 11, 11, 9, 0, tzinfo=UTC)
MOMENT = "when she needed support, her daughter and twin weren't there → gives up"
USER_ID = uuid4()
CONVERSATION_ID = uuid4()


def lead_aim(**fields: Any) -> LearningAim:
    """A Lead's Learning Aim, still being learned."""
    return LearningAim(
        aim=fields.pop("aim", "whether it happens with other people too"),
        source=LearningAimSource.CONVERSATION,
        status=fields.pop("status", LearningAimStatus.LEARNING),
        purpose=LearningAimPurpose.LEAD,
        moment=MOMENT,
        **fields,
    )


def plan(
    aim: LearningAim | None = None, choice: LeadChoice | None = None
) -> CasualPlan:
    """An earlier Casual Plan holding an aim and what it did with the Lead."""
    return CasualPlan(
        id=uuid4(),
        user_id=USER_ID,
        conversation_id=CONVERSATION_ID,
        message_id=uuid4(),
        form=CasualPlanForm(need="Be heard", learning_aim=aim, lead_choice=choice),
        need="Be heard",
        asked_why=False,
        made_at=NOW,
    )


def lead_curiosity(**fields: Any) -> Curiosity:
    """A waiting Lead Curiosity."""
    return Curiosity(
        id=uuid4(),
        user_id=USER_ID,
        question="Has it happened with other people too?",
        why="They shared this moment.",
        not_before=fields.pop("not_before", None),
        sensitivity=CuriositySensitivity.LOW,
        state=fields.pop("state", CuriosityState.WAITING),
        created_at=fields.pop("created_at", NOW),
        aim=CuriosityAim.LEARNING_AIM,
        purpose=CuriosityPurpose.LEAD,
        moment=MOMENT,
        **fields,
    )


def form(aim: LearningAim | None = None, choice: Any = None) -> CasualPlanForm:
    """A form as read from the model, before the Lead rules."""
    return CasualPlanForm(
        need="Be heard", learning_aim=aim, lead_choice=read_lead_choice(choice)
    )


def set_then(*choices: LeadChoice) -> list[CasualPlan]:
    """A chat whose first plan set the Lead without asking, then the given ones."""
    return [
        plan(lead_aim(), LeadChoice.NOT_ASKED),
        *(plan(lead_aim(), choice) for choice in choices),
    ]


def listed(journey_id: UUID, **fields: Any) -> ListedJourney:
    """A Journey the Director may pick."""
    return ListedJourney(
        number=1,
        journey_id=journey_id,
        name="Saying yes",
        stage=JourneyStage.UNDERSTAND,
        step=JourneyStepName.GET_CONTEXT,
        status=JourneyStatus.ACTIVE,
        ready=False,
        awaits_invitation=False,
        **fields,
    )


def test_a_chat_with_no_lead_has_none() -> None:
    assert chat_lead([plan(), plan()], None, False) is None


def test_a_lead_set_in_the_chat_may_wait_one_more_reply() -> None:
    lead = chat_lead(set_then(), None, False)

    assert lead is not None
    assert (lead.moment, lead.is_open, lead.replies_without_asking) == (
        MOMENT,
        True,
        1,
    )
    assert not lead.must_be_asked_now


def test_a_lead_not_asked_in_two_replies_must_be_asked_now() -> None:
    lead = chat_lead(set_then(LeadChoice.NOT_ASKED), None, False)

    assert lead is not None and lead.must_be_asked_now


def test_replies_held_for_a_listed_reason_still_count_as_waited() -> None:
    lead = chat_lead(set_then(LeadChoice.MID_STORY, LeadChoice.MID_STORY), None, False)

    assert lead is not None
    assert (lead.replies_without_asking, lead.must_be_asked_now) == (3, True)


@pytest.mark.parametrize("push", [LeadChoice.ASK, LeadChoice.REFLECT])
def test_once_asked_the_lead_is_no_longer_open(push: LeadChoice) -> None:
    lead = chat_lead(set_then(push), None, False)

    assert lead is not None
    assert (lead.asked, lead.is_open, lead.must_be_asked_now) == (True, False, False)


def test_a_brush_off_closes_the_lead() -> None:
    lead = chat_lead(set_then(LeadChoice.ASKED_TO_STOP), None, False)

    assert lead is not None
    assert (lead.closed, lead.is_open) == (True, False)


def test_a_lead_found_is_closed() -> None:
    plans = [
        *set_then(LeadChoice.ASK),
        plan(lead_aim(status=LearningAimStatus.LEARNED)),
    ]

    lead = chat_lead(plans, None, False)

    assert lead is not None and lead.closed


def test_a_carried_lead_must_be_asked_by_the_second_reply() -> None:
    carried = lead_curiosity()

    first = chat_lead([], carried, False)
    second = chat_lead([plan(None, LeadChoice.NOT_ASKED)], carried, False)

    assert first is not None and not first.must_be_asked_now
    assert first.moment == MOMENT
    assert second is not None and second.must_be_asked_now


def test_a_carried_lead_the_reply_left_out_is_still_open() -> None:
    lead = chat_lead([plan(None, LeadChoice.ASK)], lead_curiosity(), False)

    assert lead is not None
    assert (lead.asked, lead.is_open) == (False, True)


def test_a_lead_waits_while_a_promised_topic_takes_the_push() -> None:
    lead = chat_lead(set_then(LeadChoice.PROMISED_TOPIC_FIRST), None, True)

    assert lead is not None
    assert (lead.is_open, lead.is_waiting_to_be_asked, lead.must_be_asked_now) == (
        True,
        False,
        False,
    )
    assert describe_lead_for_director(lead) == ""
    assert describe_lead_for_stage_planner(lead) == ""


@pytest.mark.parametrize(
    ("written", "read"),
    [
        ("ask", LeadChoice.ASK),
        (" Reflect ", LeadChoice.REFLECT),
        ("mid_story", LeadChoice.MID_STORY),
        ("urgent_new_topic", LeadChoice.URGENT_NEW_TOPIC),
        ("asked_to_stop", LeadChoice.ASKED_TO_STOP),
        ("overwhelmed", LeadChoice.OVERWHELMED),
        ("promised_topic_first", LeadChoice.NOT_ASKED),
        ("keep it light", LeadChoice.NOT_ASKED),
        (None, LeadChoice.NOT_ASKED),
        (True, LeadChoice.NOT_ASKED),
    ],
)
def test_only_the_listed_choices_are_read(written: Any, read: LeadChoice) -> None:
    assert read_lead_choice(written) == read


def test_a_plan_with_no_lead_says_nothing_of_one() -> None:
    assert settle_lead(form(choice="ask"), None, False, False).lead_choice is None


def test_a_plan_that_sets_a_lead_keeps_its_choice() -> None:
    settled = settle_lead(form(lead_aim(), "ask"), None, False, False)

    assert settled.lead_choice == LeadChoice.ASK


def test_a_new_lead_left_for_the_next_opening_reads_as_not_asked() -> None:
    settled = settle_lead(form(lead_aim()), None, False, False)

    assert settled.lead_choice == LeadChoice.NOT_ASKED
    assert not held_back_without_reason(settled, None)


def test_a_lead_is_never_asked_while_overwhelmed() -> None:
    lead = chat_lead(set_then(LeadChoice.NOT_ASKED), None, False)

    settled = settle_lead(form(lead_aim(), "ask"), lead, True, False)

    assert settled.lead_choice == LeadChoice.OVERWHELMED
    assert not held_back_without_reason(settled, lead)


def test_overwhelmed_is_no_reason_when_they_are_not() -> None:
    lead = chat_lead(set_then(LeadChoice.NOT_ASKED), None, False)

    settled = settle_lead(form(lead_aim(), "overwhelmed"), lead, False, False)

    assert settled.lead_choice == LeadChoice.NOT_ASKED
    assert held_back_without_reason(settled, lead)


@pytest.mark.parametrize("reason", ["mid_story", "urgent_new_topic", "asked_to_stop"])
def test_a_listed_reason_holds_a_lead_that_must_be_asked(reason: str) -> None:
    lead = chat_lead(set_then(LeadChoice.NOT_ASKED), None, False)

    settled = settle_lead(form(lead_aim(), reason), lead, False, False)

    assert not held_back_without_reason(settled, lead)


def test_a_light_mood_is_not_a_reason() -> None:
    lead = chat_lead(set_then(LeadChoice.NOT_ASKED), None, False)

    settled = settle_lead(form(lead_aim(), "keep it light"), lead, False, False)

    assert held_back_without_reason(settled, lead)


def test_a_brush_off_sets_the_leads_aim_aside_as_brushed_off() -> None:
    lead = chat_lead(set_then(), None, False)

    settled = settle_lead(form(lead_aim(), "asked_to_stop"), lead, False, False)

    aim = settled.learning_aim
    assert aim is not None
    assert (aim.status, aim.changed_because) == (
        LearningAimStatus.SET_ASIDE,
        "brushed_off",
    )


def test_a_second_lead_after_the_first_closed_is_held_for_natural_chat() -> None:
    lead = chat_lead(set_then(LeadChoice.ASKED_TO_STOP), None, False)

    settled = settle_lead(
        form(lead_aim(aim="another moment"), "ask"), lead, False, False
    )

    aim = settled.learning_aim
    assert aim is not None
    assert (aim.purpose, aim.moment) == (LearningAimPurpose.NATURAL_CHAT, "")
    assert settled.lead_choice is None


def test_an_asked_lead_keeps_its_aim_while_they_answer() -> None:
    lead = chat_lead(set_then(LeadChoice.ASK), None, False)

    settled = settle_lead(form(lead_aim()), lead, False, False)

    assert settled.lead_choice is None
    assert settled.learning_aim == lead_aim()


def test_a_push_on_a_carried_lead_puts_its_curiosity_in_the_plan() -> None:
    carried = lead_curiosity()
    lead = chat_lead([], carried, False)

    settled = settle_lead(form(lead_aim(), "ask"), lead, False, False)

    [raised] = settled.curiosities
    assert (raised.curiosity_id, raised.lead, raised.moment) == (
        carried.id,
        True,
        MOMENT,
    )
    aim = settled.learning_aim
    assert aim is not None
    assert (aim.source, aim.curiosity_id) == (LearningAimSource.CURIOSITY, carried.id)


def test_a_promised_topic_takes_the_push_from_a_new_lead() -> None:
    settled = settle_lead(form(lead_aim(), "ask"), None, False, True)

    assert settled.lead_choice == LeadChoice.PROMISED_TOPIC_FIRST


def test_the_oldest_waiting_lead_is_raised() -> None:
    older = lead_curiosity(created_at=NOW - timedelta(days=1))

    assert lead_to_raise([lead_curiosity(), older], [], False) == older


@pytest.mark.parametrize(
    "lead",
    [
        lead_curiosity(times_raised=2),
        lead_curiosity(promised=True),
        replace(lead_curiosity(), purpose=CuriosityPurpose.LIFE_MAP),
    ],
)
def test_a_lead_tried_twice_or_promised_is_not_raised_as_a_lead(
    lead: Curiosity,
) -> None:
    assert lead_to_raise([lead], [], False) is None


def test_one_lead_per_chat_for_carried_leads_too() -> None:
    waiting = [lead_curiosity()]
    raised_here = [lead_curiosity(state=CuriosityState.RAISED)]

    assert lead_to_raise(waiting, raised_here, False) is None
    assert lead_to_raise(waiting, [], True) is None


def test_a_lead_is_never_an_ordinary_due_curiosity_nor_asked_in_a_check_in() -> None:
    snapshot = snapshot_for(USER, *CURIOSITIES_ON)

    assert due_curiosities([lead_curiosity()], snapshot) == []
    assert due_curiosities([lead_curiosity()], snapshot, for_check_in=True) == []


def test_a_raised_lead_not_found_waits_for_the_next_chat() -> None:
    raised = lead_curiosity(
        state=CuriosityState.RAISED, times_raised=1, not_before=date(2026, 11, 14)
    )

    settled = settle_raised_lead(raised, ThreadReaction.CHANGED_SUBJECT)

    assert (settled.state, settled.not_before) == (CuriosityState.WAITING, None)


def test_a_lead_tried_in_two_chats_is_dropped() -> None:
    raised = lead_curiosity(state=CuriosityState.RAISED, times_raised=2)

    assert settle_raised_lead(raised, None).state == CuriosityState.CLOSED


@pytest.mark.parametrize(
    "reaction", [ThreadReaction.BRUSHED_OFF, ThreadReaction.ASKED_TO_DROP]
)
def test_a_brush_off_closes_a_raised_lead(reaction: ThreadReaction) -> None:
    raised = lead_curiosity(state=CuriosityState.RAISED, times_raised=1)

    assert settle_raised_lead(raised, reaction).state == CuriosityState.CLOSED


def test_the_planner_is_told_whether_the_lead_may_still_wait() -> None:
    waiting = describe_lead_for_casual_planner(
        chat_lead(set_then(), None, False), False
    )
    due = describe_lead_for_casual_planner(
        chat_lead(set_then(LeadChoice.NOT_ASKED), None, False), False
    )

    assert MOMENT in waiting and LEAD_MAY_STILL_WAIT in waiting
    assert LEAD_MUST_BE_ASKED_NOW in due
    assert LEAD_FROM_EARLIER_CHAT not in waiting


def test_the_planner_is_told_a_lead_was_carried_asked_closed_or_waits() -> None:
    carried = describe_lead_for_casual_planner(
        chat_lead([], lead_curiosity(), False), False
    )
    asked = describe_lead_for_casual_planner(
        chat_lead(set_then(LeadChoice.ASK), None, False), False
    )
    closed = describe_lead_for_casual_planner(
        chat_lead(set_then(LeadChoice.ASKED_TO_STOP), None, False), False
    )
    promised = describe_lead_for_casual_planner(
        chat_lead(set_then(), None, True), False
    )

    assert LEAD_FROM_EARLIER_CHAT in carried
    assert asked.strip() == LEAD_ASKED_FOR_CASUAL_PLANNER.format(moment=MOMENT)
    assert closed.strip() == LEAD_CLOSED_FOR_CASUAL_PLANNER.format(moment=MOMENT)
    assert promised.strip() == LEAD_WAITS_FOR_PROMISED_TOPIC


def test_the_planner_is_told_nothing_of_a_lead_while_they_are_overwhelmed() -> None:
    lead = chat_lead(set_then(), None, False)

    assert describe_lead_for_casual_planner(lead, True) == ""


def test_a_lead_aim_reads_with_its_moment() -> None:
    aim = read_learning_aim(
        {
            "aim": "whether it happens with others",
            "from": "conversation",
            "status": "learning",
            "purpose": "lead",
            "moment": MOMENT,
        },
        {},
        {},
    )

    assert aim is not None
    assert (aim.purpose, aim.moment) == (LearningAimPurpose.LEAD, MOMENT)
    assert f"a Lead: {MOMENT}" in format_learning_aim(aim)


def test_a_lead_aim_with_no_moment_uses_its_own_words() -> None:
    aim = read_learning_aim(
        {"aim": "the boss moment", "from": "conversation", "status": "learning"}
        | {"purpose": "lead"},
        {},
        {},
    )

    assert aim is not None and aim.moment == "the boss moment"


def test_a_moment_a_listed_pattern_covers_is_no_lead() -> None:
    written = {
        "aim": "the boss moment",
        "from": "conversation",
        "status": "learning",
        "purpose": "lead",
        "moment": MOMENT,
        "covered_by_pattern": 2,
    }

    covered = read_learning_aim(written, {}, {}, pattern_numbers=[1, 2])
    not_listed = read_learning_aim(written, {}, {}, pattern_numbers=[1])

    assert covered is not None and not_listed is not None
    assert (covered.purpose, covered.moment) == (LearningAimPurpose.NATURAL_CHAT, "")
    assert not_listed.purpose == LearningAimPurpose.LEAD


def test_lead_first_is_a_valid_not_now_reason_only_while_a_lead_waits() -> None:
    held = StagePlanForm(step_aim="Hold.", not_now_reason=NotNowReason.LEAD_FIRST)

    assert valid_not_now_reason(held, False, lead_waits=True) == NotNowReason.LEAD_FIRST
    assert valid_not_now_reason(held, False, lead_waits=False) is None


def test_a_waiting_lead_keeps_the_reply_casual_before_the_due_journey() -> None:
    journey_id = uuid4()
    picked = DirectionChoice(Direction.UNDERSTAND, journey_id, "An Opening.")

    held = hold_for_lead(picked, None, True, [listed(journey_id)])

    assert (held.direction, held.journey_id, held.reason) == (
        Direction.CASUAL,
        None,
        LEAD_FIRST_REASON,
    )
    assert hold_for_lead(picked, None, False, [listed(journey_id)]) == picked


@pytest.mark.parametrize("comes_first", [{"due": True}, {"follow_up_due": True}])
def test_an_overdue_journey_or_an_agreed_time_comes_before_a_lead(
    comes_first: dict[str, bool],
) -> None:
    journey_id = uuid4()
    picked = DirectionChoice(Direction.UNDERSTAND, journey_id, "An Opening.")

    held = hold_for_lead(picked, None, True, [listed(journey_id, **comes_first)])

    assert held == picked


def test_a_lead_that_is_open_is_shown_to_the_director_and_stage_planner() -> None:
    lead = ChatLead(moment=MOMENT)

    assert MOMENT in describe_lead_for_director(lead)
    assert '"lead_first"' in describe_lead_for_stage_planner(lead)
    assert describe_lead_for_director(replace(lead, asked=True)) == ""
