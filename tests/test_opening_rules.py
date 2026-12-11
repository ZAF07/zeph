from datetime import UTC, datetime
from uuid import uuid4

import pytest

from companion.core.curiosities import NumberedCuriosity
from companion.core.models import (
    BringUpWay,
    CasualPlanForm,
    Curiosity,
    CuriosityAim,
    CuriosityPurpose,
    CuriositySensitivity,
    CuriosityState,
    CuriosityToRaise,
    LifeArea,
    OpeningCall,
)
from companion.core.openings import (
    LIFE_MAP_WAITED_NOTE,
    TAKE_THE_OPENING_NOTE,
    prompt_asks_for_opening,
    read_opening_call,
    retry_note,
    settle_opening,
)

HELD_BACK = OpeningCall.HELD_BACK_WITHOUT_VALID_REASON


def life_map_curiosity() -> Curiosity:
    """A waiting Life Map Curiosity about work."""
    return Curiosity(
        id=uuid4(),
        user_id=uuid4(),
        question="What would they tell you about this part of their life: Work?",
        why="Zeph knows little about their work.",
        not_before=None,
        sensitivity=CuriositySensitivity.LOW,
        state=CuriosityState.WAITING,
        created_at=datetime(2026, 12, 1, 9, 0, tzinfo=UTC),
        aim=CuriosityAim.LIFE_MAP,
        life_area=LifeArea.WORK,
        purpose=CuriosityPurpose.LIFE_MAP,
    )


def asked(curiosity: Curiosity) -> CuriosityToRaise:
    """The Curiosity as a plan brings it up."""
    return CuriosityToRaise(
        curiosity_id=curiosity.id,
        question=curiosity.question,
        why=curiosity.why,
        how=BringUpWay.WEAVE,
    )


def test_a_plan_that_says_nothing_about_the_opening_reads_as_not_said() -> None:
    assert read_opening_call({"need": "Just chatting"}) is None


@pytest.mark.parametrize(
    "value",
    [
        "taken",
        "mid_story",
        "busy",
        "leaving",
        "overwhelmed",
        "asked_to_stop",
        "urgent_new_topic",
    ],
)
def test_each_listed_value_is_read_as_itself(value: str) -> None:
    assert read_opening_call({"opening": f" {value.upper()} "}) == OpeningCall(value)


@pytest.mark.parametrize(
    "value",
    [None, "light_mood", "late night", "keep it light", 3, "", "closing reply"],
)
def test_anything_else_is_held_back_without_a_valid_reason(value: object) -> None:
    assert read_opening_call({"opening": value}) == HELD_BACK


def test_the_model_cannot_claim_the_code_only_value_as_a_reason() -> None:
    assert read_opening_call({"opening": "held_back_without_valid_reason"}) == HELD_BACK


def test_overwhelmed_is_a_reason_only_while_the_understanding_says_so() -> None:
    assert settle_opening(
        OpeningCall.OVERWHELMED, overwhelmed=True, asked_for=True
    ) == (OpeningCall.OVERWHELMED)
    assert (
        settle_opening(OpeningCall.OVERWHELMED, overwhelmed=False, asked_for=True)
        == HELD_BACK
    )


@pytest.mark.parametrize("call", [OpeningCall.TAKEN, OpeningCall.MID_STORY, HELD_BACK])
def test_while_overwhelmed_it_is_never_an_opening_whatever_the_plan_says(
    call: OpeningCall,
) -> None:
    assert settle_opening(call, overwhelmed=True, asked_for=True) == (
        OpeningCall.OVERWHELMED
    )


def test_a_plan_that_leaves_the_opening_out_holds_back_when_the_prompt_asks() -> None:
    assert settle_opening(None, overwhelmed=False, asked_for=True) == HELD_BACK
    assert settle_opening(None, overwhelmed=True, asked_for=True) == (
        OpeningCall.OVERWHELMED
    )


@pytest.mark.parametrize("overwhelmed", [True, False])
def test_a_prompt_without_the_field_is_never_held_to_it(overwhelmed: bool) -> None:
    assert settle_opening(None, overwhelmed=overwhelmed, asked_for=False) is None


def test_only_a_prompt_naming_the_field_asks_for_the_opening() -> None:
    assert prompt_asks_for_opening('Answer with {"need": "...", "opening": "taken"}')
    assert not prompt_asks_for_opening("Take every opening. Answer with JSON.")


@pytest.mark.parametrize(
    "call",
    [
        OpeningCall.TAKEN,
        OpeningCall.MID_STORY,
        OpeningCall.BUSY,
        OpeningCall.LEAVING,
        OpeningCall.ASKED_TO_STOP,
        OpeningCall.URGENT_NEW_TOPIC,
    ],
)
def test_the_other_calls_stand_while_they_are_not_overwhelmed(
    call: OpeningCall,
) -> None:
    assert settle_opening(call, overwhelmed=False, asked_for=True) == call


def test_a_hold_back_with_no_valid_reason_is_asked_for_again() -> None:
    form = CasualPlanForm(need="Just chatting", opening=HELD_BACK)

    assert retry_note(form, offered=()) == TAKE_THE_OPENING_NOTE


@pytest.mark.parametrize(
    "call",
    [
        OpeningCall.TAKEN,
        OpeningCall.MID_STORY,
        OpeningCall.BUSY,
        OpeningCall.LEAVING,
        OpeningCall.OVERWHELMED,
        OpeningCall.ASKED_TO_STOP,
        OpeningCall.URGENT_NEW_TOPIC,
        None,
    ],
)
def test_a_taken_opening_or_a_listed_reason_is_used_as_is(
    call: OpeningCall | None,
) -> None:
    form = CasualPlanForm(need="Just chatting", opening=call)

    assert retry_note(form, offered=()) is None


def test_a_taken_opening_that_skips_a_long_waited_life_map_one_is_asked_again() -> None:
    waited = NumberedCuriosity(1, life_map_curiosity(), chats_waited=3)
    form = CasualPlanForm(need="Just chatting", opening=OpeningCall.TAKEN)

    assert retry_note(form, offered=(waited,)) == LIFE_MAP_WAITED_NOTE.format(
        number=1, chats=3
    )


def test_a_waiting_promised_topic_comes_before_the_life_map_one() -> None:
    waited = NumberedCuriosity(1, life_map_curiosity(), chats_waited=3)
    form = CasualPlanForm(need="Just chatting", opening=OpeningCall.TAKEN)

    assert retry_note(form, offered=(waited,), promised_topic_waits=True) is None


def test_a_life_map_one_that_has_not_waited_long_never_forces_a_retry() -> None:
    not_long = NumberedCuriosity(1, life_map_curiosity())
    form = CasualPlanForm(need="Just chatting", opening=OpeningCall.TAKEN)

    assert retry_note(form, offered=(not_long,)) is None


def test_asking_another_saved_curiosity_still_passes_the_life_map_one_over() -> None:
    waited = NumberedCuriosity(1, life_map_curiosity(), chats_waited=3)
    other = NumberedCuriosity(2, life_map_curiosity())
    form = CasualPlanForm(
        need="Just chatting",
        opening=OpeningCall.TAKEN,
        curiosities=(asked(other.curiosity),),
    )

    assert retry_note(form, offered=(waited, other)) == LIFE_MAP_WAITED_NOTE.format(
        number=1, chats=3
    )


def test_asking_the_life_map_one_or_following_one_up_is_enough() -> None:
    waited = NumberedCuriosity(1, life_map_curiosity(), chats_waited=4)
    form = CasualPlanForm(
        need="Just chatting",
        opening=OpeningCall.TAKEN,
        curiosities=(asked(waited.curiosity),),
    )
    following_up = CasualPlanForm(
        need="Just chatting", opening=OpeningCall.TAKEN, follow_up_curiosity=True
    )

    assert retry_note(form, offered=(waited,)) is None
    assert retry_note(following_up, offered=(waited,)) is None


@pytest.mark.parametrize(
    "call", [OpeningCall.MID_STORY, OpeningCall.LEAVING, OpeningCall.ASKED_TO_STOP]
)
def test_a_long_waited_life_map_one_waits_when_there_is_no_free_opening(
    call: OpeningCall,
) -> None:
    waited = NumberedCuriosity(1, life_map_curiosity(), chats_waited=3)
    form = CasualPlanForm(need="Just chatting", opening=call)

    assert retry_note(form, offered=(waited,)) is None
