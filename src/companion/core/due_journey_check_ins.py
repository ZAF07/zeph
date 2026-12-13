"""How a Check-in starts or carries on the User's Due Journey (GRILL Q4).

The Check-in model is offered a Kind with `starts_due_journey` only when code
found a Due Journey and the User's latest state isn't overwhelmed. It is told
what its message does for that Journey's stage: an Understand Journey gets a
quiet Explore-style question about their life that never says the reason; a
Reflect or Act Journey not started yet gets its stage invitation; one already
started gets a short re-anchor. The User's reply then starts the
Conversation on that Journey (`ConversationService`).
"""

from collections.abc import Sequence

from companion.core.journey_manager import DueJourney
from companion.core.journey_rules import STEP_NAMES, is_started, next_step
from companion.core.models import (
    CheckInKind,
    JourneyStage,
    Understanding,
    UserSnapshot,
)
from companion.core.stage_planner import STAGE_INVITATIONS, bullet_lines

EXPLORE_CHECK_IN = (
    "Your message quietly asks about their life where it touches this: a "
    "moment, a person or a situation lately, the way a friend would (e.g. "
    '"how did things land with your sister?"). Never say or hint at why you '
    "are asking, or at any possible reason behind it."
)
EXPLORE_IDEAS = "Things worth learning, for you only, never to be said:"
INVITATION_CHECK_IN = (
    "Not started yet: your message invites them to {what}, now or another "
    "day, in your own words in the spirit of:\n{lines}\nAsk nothing else."
)
RE_ANCHOR_CHECK_IN = (
    "Already started, at step {step}: your message re-anchors it in one "
    'short line, e.g. "last time we were looking at {name}, shall we carry '
    'on?", and asks nothing else.'
)


def latest_is_overwhelmed(understandings: Sequence[Understanding]) -> bool:
    """Say whether the User's latest state, as last read, is overwhelmed.

    Args:
        understandings: Their latest Conversation's Understandings, oldest
            first.

    Returns:
        True when the newest one found them overwhelmed; False with none.
    """
    return bool(understandings) and understandings[-1].form.overwhelmed


def describe_due_journey_for_check_in(
    kinds: Sequence[CheckInKind], due: DueJourney | None, snapshot: UserSnapshot
) -> str:
    """Write the Due Journey for the Check-in model.

    Args:
        kinds: The Check-in Kinds it may choose from.
        due: The User's Due Journey; None for none.
        snapshot: The User, for the Admin-set invitation lines.

    Returns:
        How a Kind that starts the Due Journey uses it, by its stage; "" if
        no offered Kind does or none is due.
    """
    journey_kinds = [kind.name for kind in kinds if kind.starts_due_journey]
    if not journey_kinds or due is None:
        return ""
    kind_names = " or ".join(f'"{name}"' for name in journey_kinds)
    heading = (
        f"A Journey of theirs Zeph should start or carry on: {due.name} "
        f"({due.journey.stage.value}). If you choose {kind_names}:"
    )
    return f"{heading}\n{what_the_message_does(due, snapshot)}"


def what_the_message_does(due: DueJourney, snapshot: UserSnapshot) -> str:
    """Write what a Due Journey Check-in's message does, by the Journey's stage.

    Args:
        due: The Due Journey.
        snapshot: The User, for the Admin-set invitation lines.

    Returns:
        An Explore-style question for an Understand Journey, with what is
        worth learning; the stage invitation for a Reflect or Act Journey not
        started yet; otherwise a short re-anchor.
    """
    journey = due.journey
    if journey.stage == JourneyStage.UNDERSTAND:
        questions = due.formulation.exploration_questions if due.formulation else ()
        if not questions:
            return EXPLORE_CHECK_IN
        return f"{EXPLORE_CHECK_IN}\n{EXPLORE_IDEAS}\n{bullet_lines(questions)}"
    if not is_started(journey):
        invitation = STAGE_INVITATIONS[journey.stage]
        return INVITATION_CHECK_IN.format(
            what=invitation.what,
            lines=bullet_lines(snapshot.settings.get(invitation.lines)),
        )
    step = next_step(journey)
    step_name = STEP_NAMES[step.step] if step is not None else "the next step"
    return RE_ANCHOR_CHECK_IN.format(step=step_name, name=due.name)
