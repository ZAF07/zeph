from uuid import uuid4

from companion.core.casual_planner import PickedMoves, casual_reply_brief
from companion.core.models import (
    CasualPlanForm,
    MoodIntensity,
    Move,
    Need,
    UnderstandingForm,
)
from companion.core.reply_brief import (
    Direction,
    ReplyBrief,
    guidance_from_brief,
)
from companion.core.reply_tools import ReplyGuidance

BE_HEARD = Need(
    id=uuid4(),
    name="Be heard",
    when_it_fits="They want to vent.",
    how_to_reply="Let them get it out.",
    sort_order=1,
    is_fallback=False,
    ruled_out_move_ids=frozenset(),
)
MIRROR = Move(
    id=uuid4(),
    name="Mirror",
    when_it_fits="Always.",
    how_to_do_it="Say back what they said.",
    sort_order=1,
    needed_feature=None,
)
VALIDATE = Move(
    id=uuid4(),
    name="Validate",
    when_it_fits="Always.",
    how_to_do_it="Say it makes sense.",
    sort_order=2,
    needed_feature=None,
)
UNDERSTANDING = UnderstandingForm(
    mood="fed up", intensity=MoodIntensity.HIGH, cause_known=True
)
FORM = CasualPlanForm(
    need="Be heard",
    guidance="Keep it short.",
    read="It's less the work than the proving.",
    say_read=True,
)


def casual_brief() -> ReplyBrief:
    """A Casual Reply Brief with every Casual extra filled in."""
    return casual_reply_brief(
        BE_HEARD,
        PickedMoves(lead=MIRROR, support=VALIDATE),
        FORM,
        UNDERSTANDING,
        ask_why_note="Gently ask why.",
        threads_section="Bring up: the move.",
        left_alone_section="Leave alone: their dog.",
        curiosities_section="Ask: how did the talk go?",
        journey_step_section="Take the step: Explore.",
        past_days=("Tuesday: they moved.",),
        dropped_topics_section="Dropped: their ex.",
    )


def test_a_casual_form_turns_into_a_reply_brief_with_every_field() -> None:
    assert casual_brief() == ReplyBrief(
        direction=Direction.CASUAL,
        aim="What they need from you right now: Be heard.\nLet them get it out.",
        read="It's less the work than the proving.",
        lead_move=MIRROR,
        support_move=VALIDATE,
        tone=("Keep it short.", "How they seem: fed up (high)."),
        ask_why_note="Gently ask why.",
        threads="Bring up: the move.",
        curiosities="Ask: how did the talk go?",
        journey=("Take the step: Explore.",),
        boundaries=("Leave alone: their dog.", "Dropped: their ex."),
        past_days=("Tuesday: they moved.",),
    )


def test_a_casual_brief_gives_the_reply_the_guidance_it_was_given_before() -> None:
    assert guidance_from_brief(casual_brief()) == ReplyGuidance(
        boundaries="Leave alone: their dog.\n\nDropped: their ex.",
        plan=(
            "What they need from you right now: Be heard.\n"
            "Let them get it out.\n"
            "Your Read of what is really going on, to give in this reply as your "
            "view, never as fact: It's less the work than the proving.\n"
            "Lead with: Mirror. Say back what they said.\n"
            "Support it with: Validate. Say it makes sense.\n"
            "Keep it short.\n"
            "How they seem: fed up (high).\n"
            "Gently ask why.\n\n"
            "Bring up: the move.\n\n"
            "Ask: how did the talk go?\n\n"
            "Take the step: Explore."
        ),
        past_days="Past days you looked up for this reply:\n\nTuesday: they moved.",
    )


def test_a_read_not_said_now_never_reaches_the_brief() -> None:
    brief = casual_reply_brief(
        BE_HEARD,
        PickedMoves(),
        CasualPlanForm(need="Be heard", read="A read kept to itself."),
        UNDERSTANDING,
        ask_why_note="",
        threads_section="",
        left_alone_section="",
        curiosities_section="",
    )

    assert brief.read == ""
    assert "A read kept to itself." not in guidance_from_brief(brief).plan


def test_an_empty_brief_gives_the_reply_no_guidance() -> None:
    assert guidance_from_brief(ReplyBrief()) == ReplyGuidance()
