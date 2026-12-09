"""Journey nudges: casual chat invites the User to start or carry on a Journey.

Before a Casual reply, code lists the Journeys that can be nudged at a high
level (plain name, stage, whether they are on it) and says what the Casual
Planner may do: offer a nudge (at most once per Conversation, never while
the User is struggling, and only under the weekly cap), list the Journeys
after a yes, or let it go after a "not now". After the reply, code keeps
the nudge. The Director sees a nudge the last reply made, may pick a
Journey it named even past the weekly cap, and a pick accepts the nudge and
un-pauses a Journey brush-offs paused. The rules are in
`journey_nudge_rules`.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from uuid import UUID

from companion.core.direction_rules import ListedJourney, journey_name
from companion.core.journey_nudge_rules import (
    accept_nudge,
    may_offer_nudge,
    nudge_actions,
    nudgeable_journeys,
    pending_nudge,
    record_nudge_action,
    unpause_picked,
)
from companion.core.journey_rules import is_held_by_brush_offs, is_started
from companion.core.journeys import (
    formulations_by_id,
    invited_journey_ids,
    journey_cap_reached,
    journey_names,
)
from companion.core.models import (
    DirectionRecord,
    Journey,
    JourneyNudge,
    NudgeAction,
    NudgeState,
    UserSnapshot,
)
from companion.core.platform_settings import JOURNEY_NUDGE_WAIT
from companion.core.ports import Clock, Repositories

JOURNEYS_HEADER = (
    "Their Journeys, by plain name and stage (you never see their steps). You "
    "may ask lightly how one is going, at an opening, as a friend would:"
)
OFFER_NOTE = (
    "Journey nudge: you may nudge them once in this Conversation, so none of "
    "these sits forgotten. If this is an opening, ask lightly whether they want "
    'to explore their Journeys now, without listing them yet: "offer".'
)
OFFERED_NOTE = (
    "Journey nudge: Zeph's last reply was to ask whether they want to explore "
    "their Journeys. If it did and they said yes, name them all by the plain "
    'names above and ask which one: "list". If they said not now, let it go '
    'lightly: "not_now". If the last reply never asked, "none".'
)
LISTED_NOTE = (
    "Journey nudge: Zeph's last reply listed their Journeys and asked which "
    'one. If they said not now or moved on, let it go lightly: "not_now". If '
    'they still seem keen but unsure, list them again: "list".'
)
OFFER_BRIEF = (
    "Journey nudge, the one question this reply asks: say a line on what they "
    "said, then ask lightly whether they'd like to explore their Journeys now "
    "(they have {count} going). Don't name them yet, never pushy, and ask no "
    "other question."
)
LIST_BRIEF = (
    "Journey nudge, the one question this reply asks: they said yes. Name "
    "their Journeys in their own terms, {names}, and ask which one they'd like "
    "to explore now. Ask no other question."
)
NOT_NOW_BRIEF = (
    "Journey nudge: they said not now. Let it go lightly and warmly: don't "
    "push, and don't ask when."
)
DIRECTOR_OFFERED = (
    "Journey nudge: Zeph's last reply asked whether they want to explore their "
    'Journeys, without naming them yet. A yes alone ("sure!", "ok") is not '
    "a pick: answer Casual, so the next reply names them and asks which. Pick "
    "one of these only if their message names it or what it is about, or "
    'leaves it to Zeph ("whatever you think", "you pick"): then pick the one '
    "that fits them best now:"
)
DIRECTOR_LISTED = (
    "Journey nudge: Zeph's last reply named these Journeys and asked which one "
    "they'd like to explore now. Pick the one their message picks; for "
    '"whatever you think" or "you pick", pick the one that fits them best '
    "now. If they say not now or move on, answer Casual:"
)


@dataclass(frozen=True)
class NudgeOptions:
    """What the Casual Planner may do about a Journey nudge in one reply.

    Attributes:
        section: What it is shown: their Journeys at a high level and the
            nudge note; "" for nothing.
        allowed: What it may answer for "journey_nudge".
        journey_ids: The Journeys that can be nudged now, in order.
        names: Each of those Journeys' plain names, by ID.
        nudge: The Conversation's nudge; None for none yet.
    """

    section: str = ""
    allowed: frozenset[NudgeAction] = frozenset()
    journey_ids: tuple[UUID, ...] = ()
    names: Mapping[UUID, str] = field(default_factory=dict)
    nudge: JourneyNudge | None = None


NO_NUDGE_OPTIONS = NudgeOptions()


def describe_journey_for_casual(journey: Journey, name: str, invited: bool) -> str:
    """Write one Journey as the Casual Planner reads it: no step details.

    Args:
        journey: The Journey.
        name: Its plain name.
        invited: Whether its stage invitation is waiting or asked.

    Returns:
        E.g. "- Saying yes before checking: Reflect, they're on it."
    """
    if is_held_by_brush_offs(journey):
        where = "paused for a while"
    elif invited and not is_started(journey):
        where = "invited, not started yet"
    else:
        where = "they're on it"
    return f"- {name}: {journey.stage.value.capitalize()}, {where}."


def nudge_note(allowed: frozenset[NudgeAction], nudge: JourneyNudge | None) -> str:
    """Write the nudge note the Casual Planner reads.

    Args:
        allowed: What it may answer.
        nudge: The Conversation's nudge; None for none.

    Returns:
        The note for offering, answering an offer or answering a list; ""
        when it may do nothing.
    """
    if NudgeAction.OFFER in allowed:
        return OFFER_NOTE
    if not allowed or nudge is None:
        return ""
    return LISTED_NOTE if nudge.state == NudgeState.LISTED else OFFERED_NOTE


def join_names(names: Sequence[str]) -> str:
    """Join plain names the way a person would say them.

    Args:
        names: The names.

    Returns:
        E.g. "X, Y and Z".
    """
    if len(names) <= 1:
        return "".join(names)
    return f"{', '.join(names[:-1])} and {names[-1]}"


def nudge_brief(action: NudgeAction, options: NudgeOptions) -> str:
    """Write what the reply is told to do about the nudge.

    Args:
        action: What the Casual Plan does about it.
        options: What the Casual Planner was offered.

    Returns:
        The line for the Reply Brief; "" for none.
    """
    names = [options.names[journey_id] for journey_id in options.journey_ids]
    if action == NudgeAction.OFFER:
        return OFFER_BRIEF.format(count=len(names))
    if action == NudgeAction.LIST:
        return LIST_BRIEF.format(names=join_names(names))
    if action == NudgeAction.NOT_NOW:
        return NOT_NOW_BRIEF
    return ""


def describe_nudge_for_director(
    nudge: JourneyNudge | None, listed: Sequence[ListedJourney]
) -> str:
    """Write a nudge the last reply made, as the Director reads it.

    Args:
        nudge: The nudge their latest message answers; None for none.
        listed: The Journeys the Director may pick.

    Returns:
        The nudge with each of its Journeys the Director may pick, by
        number, and a blank line; "" for none.
    """
    if nudge is None:
        return ""
    lines = [
        f"- [{item.number}] {item.name}"
        for item in listed
        if item.journey_id in nudge.journey_ids
    ]
    if not lines:
        return ""
    header = DIRECTOR_LISTED if nudge.state == NudgeState.LISTED else DIRECTOR_OFFERED
    return f"{header}\n" + "\n".join(lines) + "\n\n"


class JourneyNudger:
    """Says what a Casual reply may do about a Journey nudge, and keeps it."""

    def __init__(self, repositories: Repositories, clock: Clock) -> None:
        """Set up the nudger.

        Args:
            repositories: Where Journeys, Curiosities, Direction records and
                Journey nudges are stored.
            clock: Tells the current time.
        """
        self._repositories = repositories
        self._clock = clock

    def options(
        self,
        snapshot: UserSnapshot,
        conversation_id: UUID,
        direction_id: UUID,
        struggling: bool,
    ) -> NudgeOptions:
        """Say what the Casual Planner may do about a nudge in this reply.

        Args:
            snapshot: The User being answered.
            conversation_id: The Conversation being replied in.
            direction_id: This reply's Direction record.
            struggling: Whether the Understanding found them struggling:
                then it is shown nothing.

        Returns:
            Their Journeys that can be nudged, and what it may answer; none
            while they are struggling or have no such Journey.
        """
        if struggling:
            return NO_NUDGE_OPTIONS
        user_id = snapshot.user.id
        journeys = self._repositories.journeys.list_for_user(user_id)
        if not journeys:
            return NO_NUDGE_OPTIONS
        now = self._clock.now()
        invited = invited_journey_ids(self._repositories, user_id, journeys)
        nudgeable = nudgeable_journeys(
            journeys,
            invited,
            snapshot.tier,
            now,
            snapshot.settings.get(JOURNEY_NUDGE_WAIT),
        )
        if not nudgeable:
            return NO_NUDGE_OPTIONS
        plain = journey_names(
            nudgeable, formulations_by_id(self._repositories, user_id)
        )
        names = {
            journey.id: journey_name(journey.stage, plain.get(journey.id))
            for journey in nudgeable
        }
        nudge = self._repositories.journey_nudges.get_for_conversation(conversation_id)
        pending = pending_nudge(
            nudge, self._previous_direction_id(conversation_id, direction_id)
        )
        allowed = nudge_actions(
            may_offer_nudge(
                struggling,
                nudge,
                journey_cap_reached(self._repositories, snapshot, now),
                len(nudgeable),
            ),
            pending,
        )
        lines = "\n".join(
            describe_journey_for_casual(
                journey, names[journey.id], journey.id in invited
            )
            for journey in nudgeable
        )
        note = nudge_note(allowed, pending)
        return NudgeOptions(
            section=f"\n\n{JOURNEYS_HEADER}\n{lines}" + (f"\n{note}" if note else ""),
            allowed=allowed,
            journey_ids=tuple(journey.id for journey in nudgeable),
            names=names,
            nudge=nudge,
        )

    def record(
        self,
        snapshot: UserSnapshot,
        conversation_id: UUID,
        direction_id: UUID,
        action: NudgeAction,
        options: NudgeOptions,
    ) -> None:
        """Keep what a sent Casual reply did about the nudge.

        Args:
            snapshot: The User answered.
            conversation_id: The Conversation replied in.
            direction_id: The reply's Direction record.
            action: What the Casual Plan did about the nudge.
            options: What the Casual Planner was offered.
        """
        changed = record_nudge_action(
            options.nudge,
            action,
            snapshot.user.id,
            conversation_id,
            direction_id,
            options.journey_ids,
            self._clock.now(),
        )
        if changed is not None:
            self._repositories.journey_nudges.save(changed)

    def pending_for_director(
        self, conversation_id: UUID, current: DirectionRecord | None
    ) -> JourneyNudge | None:
        """Find the nudge the User's latest message answers, for the Director.

        Args:
            conversation_id: The Conversation being replied in.
            current: The Conversation's latest Direction record; None for none.

        Returns:
            The nudge the last reply offered or listed; None otherwise.
        """
        if current is None:
            return None
        return pending_nudge(
            self._repositories.journey_nudges.get_for_conversation(conversation_id),
            current.id,
        )

    def accept_if_picked(self, nudge: JourneyNudge, journey_id: UUID | None) -> None:
        """Keep the Journey the User picked after a nudge, un-pausing it.

        Args:
            nudge: The nudge their latest message answers.
            journey_id: The Journey the Director picked; None for Casual.
                Nothing is kept unless the nudge named it.
        """
        if journey_id is None or journey_id not in nudge.journey_ids:
            return
        now = self._clock.now()
        self._repositories.journey_nudges.save(accept_nudge(nudge, journey_id, now))
        journey = next(
            (
                journey
                for journey in self._repositories.journeys.list_for_user(nudge.user_id)
                if journey.id == journey_id
            ),
            None,
        )
        if journey is None:
            return
        carried_on = unpause_picked(journey, now)
        if carried_on != journey:
            self._repositories.journeys.save(carried_on)

    def _previous_direction_id(
        self, conversation_id: UUID, direction_id: UUID
    ) -> UUID | None:
        """Find the Direction record of the reply before this one.

        Args:
            conversation_id: The Conversation being replied in.
            direction_id: This reply's Direction record.

        Returns:
            The record just before it in the Conversation; None for none.
        """
        records = self._repositories.directions.list_for_conversation(conversation_id)
        ids = [record.id for record in records]
        if direction_id not in ids:
            return ids[-1] if ids else None
        index = ids.index(direction_id)
        return ids[index - 1] if index > 0 else None
