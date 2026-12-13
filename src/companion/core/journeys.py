"""Journeys: the Reflect and Act Journeys made, and the steps replies take.

When a Formulation becomes Supported and relevant for a User whose Tier
includes Reflect, code makes its Reflect Journey, every step pending; after
a Reflection, an Act Tier User gets an Act Journey the same way. Each waits
for its stage invitation, which its Stage Planner asks at an Opening once
it is the Due Journey. Each Journey step is planned by its Stage Planner.
The Casual Planner never sees Journeys: Zeph leads them through the Due
Journey (ADR-0046). The Journey Manager (`journey_manager`) keeps the
steps replies take and the weekly cap. The rules are in `journey_rules`.
"""

import logging
import math
from collections.abc import Collection, Mapping, Sequence
from datetime import datetime
from uuid import UUID

from companion.core.formulation_rules import (
    count_evidence_by_formulation,
    is_held_back,
)
from companion.core.journey_rules import (
    OfferedStep,
    formulation_of,
    is_inconclusive,
    new_journey,
    plain_name_from,
)
from companion.core.memory_retrieval import format_local_time
from companion.core.models import (
    Formulation,
    FormulationStatus,
    Journey,
    JourneyStage,
    JourneyStepName,
    JourneyStepStatus,
    Tier,
    UserSnapshot,
)
from companion.core.ports import Clock, Repositories
from companion.core.timing import local_now
from companion.core.understand_states import woken_by_new_words

logger = logging.getLogger(__name__)

ONLY_IF_THEY_RAISE = "Take it only if their own latest message raises this topic."
FOLLOW_UP_DUE = (
    "The time they agreed for this has come: they chose it, so take it in this "
    "reply, woven in naturally, unless they are upset, busy or leaving; if it "
    "doesn't fit, it goes on its own once this chat goes quiet."
)
ASK_NEW_TIME = (
    "The time they agreed for this came while their Check-ins were paused, so "
    "nothing was sent. Take it in this reply if it fits: say you held off, and "
    "ask, gently, what day and time would suit them now."
)


def journeys_to_make(
    user_id: UUID,
    tier: Tier,
    journeys: Sequence[Journey],
    formulations: Sequence[Formulation],
    held_back_ids: frozenset[UUID],
    now: datetime,
    declined: Collection[tuple[UUID, JourneyStage]] = frozenset(),
) -> list[Journey]:
    """List the Reflect and Act Journeys to make, each with every step pending.

    Each waits for its stage invitation, which its Stage Planner asks at an
    Opening once it is the Due Journey. For an Act Tier User, each Reflect
    Journey ended with its Reflection kept whose Formulation has no Act
    Journey and wasn't declined for Act gets one. Each Supported and
    relevant Formulation with no Reflect Journey, not held back by
    brush-offs and not declined for good, gets a Reflect Journey.

    Args:
        user_id: The User.
        tier: Their Tier; none is made unless it includes Reflect, and no
            Act Journey unless it includes Act.
        journeys: Their Journeys.
        formulations: Their Formulations, the first written first.
        held_back_ids: Their Formulations brush-offs hold back, by ID.
        now: The current time.
        declined: The Formulations and stages the User declined for good
            (a second "no"); never made again.

    Returns:
        The new Journeys, Act ones first; empty for none.
    """
    if not tier.includes(Tier.REFLECT):
        return []
    by_id = {formulation.id: formulation for formulation in formulations}
    act = (
        act_journeys_to_make(user_id, journeys, by_id, now, declined)
        if tier.includes(Tier.ACT)
        else []
    )
    with_journey = {
        journey.formulation_id
        for journey in journeys
        if journey.stage == JourneyStage.REFLECT
    }
    reflect = [
        new_journey(user_id, formulation.id, JourneyStage.REFLECT, now)
        for formulation in formulations
        if formulation.status == FormulationStatus.SUPPORTED_AND_RELEVANT
        and formulation.id not in with_journey
        and formulation.id not in held_back_ids
        and (formulation.id, JourneyStage.REFLECT) not in declined
    ]
    return [*act, *reflect]


def has_reflection(journey: Journey) -> bool:
    """Say whether a Reflect Journey ended with its Reflection kept.

    Args:
        journey: The Journey.

    Returns:
        True for a Reflect Journey whose "What I see now" step was reached.
    """
    return journey.stage == JourneyStage.REFLECT and any(
        step.step == JourneyStepName.WHAT_I_SEE_NOW
        and step.status == JourneyStepStatus.REACHED
        for step in journey.steps
    )


def act_journeys_to_make(
    user_id: UUID,
    journeys: Sequence[Journey],
    formulations: Mapping[UUID, Formulation],
    now: datetime,
    declined: Collection[tuple[UUID, JourneyStage]],
) -> list[Journey]:
    """List the Act Journeys to make after a Reflection.

    Args:
        user_id: The User, whose Tier includes Act.
        journeys: Their Journeys.
        formulations: Their Formulations, by ID.
        now: The current time.
        declined: The Formulations and stages they declined for good.

    Returns:
        A new Act Journey for each Formulation whose Reflect Journey ended
        with a Reflection and that has no Act Journey and wasn't declined
        for Act.
    """
    with_act = {
        journey.formulation_id
        for journey in journeys
        if journey.stage == JourneyStage.ACT
    }
    made: list[Journey] = []
    for journey in journeys:
        formulation = formulation_of(journey, formulations)
        if (
            formulation is None
            or not has_reflection(journey)
            or formulation.id in with_act
            or (formulation.id, JourneyStage.ACT) in declined
        ):
            continue
        made.append(new_journey(user_id, formulation.id, JourneyStage.ACT, now))
        with_act.add(formulation.id)
    return made


class StageJourneyMaker:
    """Makes the Reflect and Act Journeys due for a User.

    It runs at Conversation end, after the Curiosity step, once the
    Formulations' statuses are up to date, and when a Formulation is
    recognised.
    """

    def __init__(self, repositories: Repositories, clock: Clock) -> None:
        """Set up the maker.

        Args:
            repositories: Where Journeys and Formulations are stored.
            clock: Tells the current time.
        """
        self._repositories = repositories
        self._clock = clock

    def make(self, snapshot: UserSnapshot) -> list[Journey]:
        """Make and save the Reflect and Act Journeys due for a User, if any.

        Args:
            snapshot: The User.

        Returns:
            The Journeys made.
        """
        if not snapshot.tier.includes(Tier.REFLECT):
            return []
        repositories = self._repositories
        user_id = snapshot.user.id
        store = repositories.formulations
        counts_by_id = count_evidence_by_formulation(store.list_assessed(user_id))
        formulations = store.list_for_user(user_id)
        made = journeys_to_make(
            user_id,
            snapshot.tier,
            repositories.journeys.list_for_user(user_id),
            formulations,
            frozenset(
                formulation.id
                for formulation in formulations
                if formulation.id in counts_by_id
                and is_held_back(formulation, counts_by_id[formulation.id])
            ),
            self._clock.now(),
            repositories.journeys.list_declined(user_id),
        )
        for journey in made:
            repositories.journeys.save(journey)
        return made


def closeness(first: Sequence[float], second: Sequence[float]) -> float:
    """Say how close two embeddings are in meaning.

    Args:
        first: One embedding.
        second: The other.

    Returns:
        Their cosine similarity; 0 when either is all zeros.
    """
    dot = sum(a * b for a, b in zip(first, second, strict=True))
    norms = math.sqrt(sum(a * a for a in first)) * math.sqrt(sum(b * b for b in second))
    return dot / norms if norms else 0.0


def upcoming_note(upcoming_at: datetime, time_zone: str | None) -> str:
    """Write the note on a step whose agreed time is still to come.

    Args:
        upcoming_at: The time they agreed.
        time_zone: The User's IANA time zone.

    Returns:
        When they agreed to come back to it, and that it may be taken if
        they raise it, e.g. to move the time.
    """
    return (
        "They agreed to come back to this on "
        f"{format_local_time(local_now(time_zone, upcoming_at))}; Zeph will "
        "follow up then. Take it now only if they bring it up, e.g. to move "
        "that time or to start now."
    )


def step_notes(offered: OfferedStep, time_zone: str | None) -> list[str]:
    """Write the notes on when a reply may take a step.

    Args:
        offered: The step and its terms.
        time_zone: The User's IANA time zone, for an agreed time.

    Returns:
        Whether its agreed time has come (or came during a pause), is still
        to come, or it may be taken only if they raise it; empty for none.
    """
    if offered.upcoming_at is not None:
        return [upcoming_note(offered.upcoming_at, time_zone)]
    return [
        note
        for note, applies in (
            (ASK_NEW_TIME, offered.ask_new_time),
            (FOLLOW_UP_DUE, offered.follow_up_due and not offered.ask_new_time),
            (ONLY_IF_THEY_RAISE, offered.only_if_they_raise),
        )
        if applies
    ]


def formulations_by_id(
    repositories: Repositories, user_id: UUID
) -> dict[UUID, Formulation]:
    """Read a User's Formulations, by ID.

    Args:
        repositories: Where Formulations are stored.
        user_id: The User.

    Returns:
        Their Formulations, by ID.
    """
    return {
        formulation.id: formulation
        for formulation in repositories.formulations.list_for_user(user_id)
    }


def wake_inconclusive_journeys(
    repositories: Repositories, user_id: UUID, now: datetime
) -> None:
    """Make a User's Inconclusive Journeys active again on new matching words.

    It runs at Conversation end, once the Formulations' evidence is up to
    date: an Inconclusive Journey is active again when the User said
    something supporting its Formulation after it was left
    (`woken_by_new_words`).

    Args:
        repositories: Where Journeys and Formulations are stored.
        user_id: The User whose Conversation ended.
        now: The current time.
    """
    resting = [
        journey
        for journey in repositories.journeys.list_for_user(user_id)
        if is_inconclusive(journey) and journey.formulation_id is not None
    ]
    if not resting:
        return
    counts_by_id = count_evidence_by_formulation(
        repositories.formulations.list_assessed(user_id)
    )
    for journey in resting:
        counts = (
            counts_by_id.get(journey.formulation_id)
            if journey.formulation_id is not None
            else None
        )
        woken = woken_by_new_words(
            journey, counts.newest_supporting_at if counts else None, now
        )
        if woken is not None:
            repositories.journeys.save(woken)


def journey_names(
    journeys: Sequence[Journey], formulations: Mapping[UUID, Formulation]
) -> dict[UUID, str]:
    """Name each Journey that has a Formulation, in the User's terms.

    Args:
        journeys: The User's Journeys.
        formulations: Their Formulations, by ID.

    Returns:
        Each named Journey's plain name, by Journey ID.
    """
    names = {}
    for journey in journeys:
        formulation = (
            formulations.get(journey.formulation_id) if journey.formulation_id else None
        )
        if formulation is not None:
            names[journey.id] = formulation.plain_name or plain_name_from(
                formulation.hypothesis
            )
    return names
