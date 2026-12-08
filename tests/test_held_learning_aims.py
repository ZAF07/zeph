from datetime import UTC, datetime
from uuid import uuid4

from companion.core.held_learning_aims import aims_held_in, learned_curiosity_ids
from companion.core.models import (
    CasualPlan,
    CasualPlanForm,
    LearningAim,
    LearningAimSource,
    LearningAimStatus,
)

CURIOSITY_ID = uuid4()
THREAD_ID = uuid4()
MONEY = LearningAim(
    aim="understand their money situation",
    source=LearningAimSource.CONVERSATION,
    status=LearningAimStatus.LEARNING,
    still_missing=("any debts",),
)
COOKING = LearningAim(
    aim="keep the chat going about dinner",
    source=LearningAimSource.ENGAGING,
    status=LearningAimStatus.LEARNING,
)
PRESENTATION = LearningAim(
    aim="how the board presentation went",
    source=LearningAimSource.CURIOSITY,
    status=LearningAimStatus.LEARNING,
    curiosity_id=CURIOSITY_ID,
    curiosity_question="How did the presentation go?",
)


def plan_holding(aim: LearningAim | None, is_fallback: bool = False) -> CasualPlan:
    """A Casual Plan whose form holds the given Learning Aim."""
    return CasualPlan(
        id=uuid4(),
        user_id=uuid4(),
        conversation_id=uuid4(),
        message_id=uuid4(),
        form=CasualPlanForm(need="Just chatting", learning_aim=aim),
        need="Just chatting",
        asked_why=False,
        made_at=datetime(2026, 12, 1, tzinfo=UTC),
        is_fallback=is_fallback,
    )


def test_an_aim_held_across_replies_is_one_aim_at_its_last_state() -> None:
    later = LearningAim(
        aim="understand their money situation: savings",
        source=LearningAimSource.CONVERSATION,
        status=LearningAimStatus.LEARNING,
        still_missing=("any debts", "any job"),
    )

    [held] = aims_held_in(
        [plan_holding(MONEY), plan_holding(None), plan_holding(later)]
    )

    assert held.aim == later
    assert not held.brushed_off


def test_a_later_reply_keeps_the_curiosity_an_earlier_one_named() -> None:
    unnamed = LearningAim(
        aim=PRESENTATION.aim,
        source=LearningAimSource.CURIOSITY,
        status=LearningAimStatus.LEARNED,
    )

    [held] = aims_held_in([plan_holding(PRESENTATION), plan_holding(unnamed)])

    assert held.aim.curiosity_id == CURIOSITY_ID
    assert held.aim.curiosity_question == "How did the presentation go?"
    assert learned_curiosity_ids(
        [plan_holding(PRESENTATION), plan_holding(unnamed)]
    ) == {CURIOSITY_ID}


def test_a_later_reply_keeps_the_thread_an_earlier_one_named() -> None:
    from_thread = LearningAim(
        aim="how things are with Mei",
        source=LearningAimSource.THREAD,
        status=LearningAimStatus.LEARNING,
        thread_id=THREAD_ID,
        thread_title="Falling-out with Mei",
    )

    [held] = aims_held_in(
        [
            plan_holding(from_thread),
            plan_holding(
                LearningAim(
                    aim="how things are with Mei",
                    source=LearningAimSource.THREAD,
                    status=LearningAimStatus.LEARNING,
                )
            ),
        ]
    )

    assert held.aim.thread_id == THREAD_ID


def test_a_new_aim_starts_when_it_says_why_it_changed() -> None:
    changed = LearningAim(
        aim="how they feel about the engagement",
        source=LearningAimSource.CONVERSATION,
        status=LearningAimStatus.LEARNING,
        changed_because="something richer came up",
    )

    held = aims_held_in([plan_holding(MONEY), plan_holding(changed)])

    assert [item.aim.aim for item in held] == [MONEY.aim, changed.aim]
    assert not any(item.brushed_off for item in held)


def test_the_next_aim_saying_brushed_off_marks_the_one_before() -> None:
    next_aim = LearningAim(
        aim=COOKING.aim,
        source=COOKING.source,
        status=COOKING.status,
        changed_because="brushed_off",
    )

    [money, cooking] = aims_held_in([plan_holding(MONEY), plan_holding(next_aim)])

    assert money.brushed_off
    assert not cooking.brushed_off


def test_an_aim_set_aside_as_brushed_off_is_the_same_aim_brushed_off() -> None:
    set_aside = LearningAim(
        aim=MONEY.aim,
        source=MONEY.source,
        status=LearningAimStatus.SET_ASIDE,
        changed_because="brushed_off",
    )

    [held] = aims_held_in([plan_holding(MONEY), plan_holding(set_aside)])

    assert held.brushed_off
    assert held.aim.status == LearningAimStatus.SET_ASIDE


def test_an_aim_come_back_to_is_listed_once_where_it_last_stood() -> None:
    back = LearningAim(
        aim=MONEY.aim,
        source=MONEY.source,
        status=LearningAimStatus.LEARNED,
        changed_because="they came back to it",
    )

    held = aims_held_in(
        [
            plan_holding(MONEY),
            plan_holding(PRESENTATION),
            plan_holding(back),
        ]
    )

    assert [item.aim.aim for item in held] == [PRESENTATION.aim, MONEY.aim]
    assert held[-1].aim.status == LearningAimStatus.LEARNED


def test_a_fallback_casual_planner_is_skipped() -> None:
    learned = LearningAim(
        aim=MONEY.aim, source=MONEY.source, status=LearningAimStatus.LEARNED
    )

    [held] = aims_held_in([plan_holding(MONEY), plan_holding(learned, True)])

    assert held.aim == MONEY


def test_an_unnamed_aim_in_other_words_never_takes_the_last_ones_curiosity() -> None:
    kitten_id = uuid4()
    move_in = LearningAim(
        aim="when they'll move into the van",
        source=LearningAimSource.CURIOSITY,
        status=LearningAimStatus.LEARNING,
        curiosity_id=CURIOSITY_ID,
        curiosity_question="So when do you move in?",
    )
    kitten_learned = LearningAim(
        aim="how they feel about the kitten now",
        source=LearningAimSource.CURIOSITY,
        status=LearningAimStatus.LEARNED,
        curiosity_id=kitten_id,
        curiosity_question="How are you feeling about the kitten now?",
    )
    move_in_unnamed = LearningAim(
        aim=move_in.aim,
        source=LearningAimSource.CURIOSITY,
        status=LearningAimStatus.LEARNING,
        learned_so_far=("lease still undecided",),
    )
    plans = [
        plan_holding(move_in),
        plan_holding(kitten_learned),
        plan_holding(move_in_unnamed),
    ]

    held = aims_held_in(plans)

    assert [(item.aim.curiosity_id, item.aim.status) for item in held] == [
        (kitten_id, LearningAimStatus.LEARNED),
        (CURIOSITY_ID, LearningAimStatus.LEARNING),
    ]
    assert held[-1].aim.learned_so_far == ("lease still undecided",)
    assert learned_curiosity_ids(plans) == {kitten_id}


def test_an_unnamed_aim_in_other_words_starts_its_own_aim() -> None:
    reworded = LearningAim(
        aim="what the board made of the numbers",
        source=LearningAimSource.CURIOSITY,
        status=LearningAimStatus.LEARNING,
    )

    held = aims_held_in([plan_holding(PRESENTATION), plan_holding(reworded)])

    assert [item.aim.curiosity_id for item in held] == [CURIOSITY_ID, None]
