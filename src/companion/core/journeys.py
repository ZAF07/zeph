"""Journeys: stage invitations at Conversation end, and steering in each reply.

When a Formulation becomes Supported and relevant for a User whose Tier
includes Reflect, code makes its Reflect Journey (every step pending) and a
"start Reflect" invitation Curiosity targeting the first step. Before each
reply, code lists the active Journeys' next steps in order for the Reply
Plan, which takes one at an opening or none; the step taken is kept for the
weekly cap and moves to in progress. The rules are in `journey_rules`.
"""

import logging
import math
from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import datetime
from uuid import UUID, uuid4

from companion.core.formulation_rules import (
    count_evidence_by_formulation,
    is_held_back,
)
from companion.core.journey_follow_up_rules import new_follow_up
from companion.core.journey_rules import (
    STEP_NAMES,
    WEEK,
    JourneyLimits,
    OfferedStep,
    apply_user_raised,
    formulation_of,
    is_due_to_ask_again,
    is_paused_by_tier,
    is_woven_follow_up,
    limits_from,
    may_start_another,
    new_journey,
    next_step,
    order_steps,
    raiser_for,
    start_step,
    steps_to_offer,
    weekly_cap_reached,
    zeph_asks_this_week,
)
from companion.core.knowledge_retrieval import format_knowledge_entry
from companion.core.life_map import list_life_areas
from companion.core.memory_retrieval import format_local_time
from companion.core.models import (
    Curiosity,
    CuriosityAim,
    CuriosityChanges,
    CuriosityPurpose,
    CuriositySensitivity,
    CuriosityState,
    Formulation,
    FormulationStatus,
    Journey,
    JourneyAsk,
    JourneyStage,
    LearningAim,
    LearningAimPurpose,
    LearningAimSource,
    LearningAimStatus,
    ReplyPlanForm,
    TakenJourneyStep,
    Tier,
    UserSnapshot,
)
from companion.core.platform_settings import (
    INVITATION_LINES_FOLLOW_UP_TIME,
    INVITATION_LINES_START_REFLECT,
)
from companion.core.ports import Clock, Embedder, Repositories
from companion.core.timing import local_now

logger = logging.getLogger(__name__)

INVITATION_WHY = "They recognised this possible reason about themselves."
INVITATION_GOAL = (
    "Whether they want to look at what it means for their life: now, or at a "
    "day and time they pick."
)
ASK_AGAIN_GOAL = (
    "Whether they want to go on looking at what it means for their life, now "
    "or at a day and time they pick; asked once, gently, after they said no "
    "before."
)
JOURNEY_STEPS_HEADER = (
    "Journey next steps: where Zeph is heading with each Journey, most to "
    "weigh first. Take one only at an opening: a pause, a topic winding down, "
    "a casual hello, or something they just said that leads there; never "
    "mid-story, upset, busy or leaving. Take at most one, or none. Ask "
    "toward its goal in your own words, one easy question, never a lecture. "
    "If their own latest message brings one up, even only to put it off, pick "
    "a day and time or move one, take it with raised_by_user true, so the "
    "time they pick is kept:"
)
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


@dataclass(frozen=True)
class JourneySteps:
    """The Journey steps a reply may take, numbered as the Reply Plan reads them.

    Attributes:
        offered: The steps, by number, most to weigh first.
        descriptions: What the Reply Plan is shown for each, by number.
    """

    offered: Mapping[int, OfferedStep] = field(default_factory=dict)
    descriptions: Mapping[int, str] = field(default_factory=dict)

    def find(self, step_id: UUID) -> OfferedStep | None:
        """Find an offered step by its ID.

        Args:
            step_id: The Journey Step's ID.

        Returns:
            The offered step; None if it wasn't offered.
        """
        return next(
            (item for item in self.offered.values() if item.step.id == step_id),
            None,
        )


NO_JOURNEY_STEPS = JourneySteps()


def invitation_curiosity(
    journey: Journey, formulation: Formulation, now: datetime, ask_again: bool
) -> Curiosity | None:
    """Write the Curiosity that invites the User to start, or go on with, a stage.

    Args:
        journey: The Journey, with its steps.
        formulation: Its Formulation.
        now: When it is written.
        ask_again: Whether it asks once more after a first "no".

    Returns:
        A waiting Journey invitation, due at once with no last day, with
        purpose Journey and the Journey's next step its target; None when
        no step is left.
    """
    step = next_step(journey)
    if step is None:
        return None
    question = (
        "Ask once more, gently, whether they'd like to go on looking at what "
        "this possible reason means for their life, now or another day; "
        "they said no before, so make it easy to say no again"
        if ask_again
        else "Invite them to look at what this possible reason means for their "
        "life: where it shows up for them. Ask whether now or another day"
    )
    return Curiosity(
        id=uuid4(),
        user_id=journey.user_id,
        question=f"{question}: {formulation.hypothesis}",
        why=INVITATION_WHY,
        not_before=None,
        sensitivity=CuriositySensitivity.MEDIUM,
        state=CuriosityState.WAITING,
        created_at=now,
        aim=CuriosityAim.JOURNEY_INVITATION,
        goal=ASK_AGAIN_GOAL if ask_again else INVITATION_GOAL,
        formulation_id=formulation.id,
        knowledge_version_id=formulation.knowledge_version_id,
        purpose=CuriosityPurpose.JOURNEY,
        journey_step_id=step.id,
    )


@dataclass(frozen=True)
class PlannedInvitation:
    """A stage invitation to save, with the Journey it is for.

    Attributes:
        journey: The Journey, new or paused after a "no".
        curiosity: The invitation Curiosity.
        is_new_journey: Whether the Journey is new.
    """

    journey: Journey
    curiosity: Curiosity
    is_new_journey: bool


def plan_invitation(
    user_id: UUID,
    tier: Tier,
    journeys: Sequence[Journey],
    formulations: Sequence[Formulation],
    held_back_ids: frozenset[UUID],
    open_invitations: Sequence[Curiosity],
    limits: JourneyLimits,
    now: datetime,
    declined: Collection[tuple[UUID, JourneyStage]] = frozenset(),
) -> PlannedInvitation | None:
    """Plan the one stage invitation to write, if any.

    Only one waits at a time. First, a Journey whose pause after a first
    "no" has ended is asked about once more. Else, while the User has room
    for another active Journey, the first Supported and relevant
    Formulation with no Reflect Journey, not held back by brush-offs and
    not declined for good, gets one, with a "start Reflect" invitation.

    Args:
        user_id: The User.
        tier: Their Tier; none is written unless it includes Reflect.
        journeys: Their Journeys.
        formulations: Their Formulations, the first written first.
        held_back_ids: Their Formulations brush-offs hold back, by ID.
        open_invitations: Their invitation Curiosities still waiting or
            raised.
        limits: The Admin-set Journey limits.
        now: The current time.
        declined: The Formulations and stages the User declined for good
            (a second "no"); never offered again.

    Returns:
        The invitation and its Journey; None when none is due.
    """
    if not tier.includes(Tier.REFLECT) or open_invitations:
        return None
    by_id = {formulation.id: formulation for formulation in formulations}
    for journey in journeys:
        formulation = formulation_of(journey, by_id)
        if (
            formulation is not None
            and is_due_to_ask_again(journey, now)
            and not is_paused_by_tier(journey, tier)
        ):
            curiosity = invitation_curiosity(journey, formulation, now, ask_again=True)
            if curiosity is not None:
                return PlannedInvitation(journey, curiosity, is_new_journey=False)
    if not may_start_another(journeys, limits.active_at_once):
        return None
    with_journey = {
        journey.formulation_id
        for journey in journeys
        if journey.stage == JourneyStage.REFLECT
    }
    for formulation in formulations:
        if (
            formulation.status == FormulationStatus.SUPPORTED_AND_RELEVANT
            and formulation.id not in with_journey
            and formulation.id not in held_back_ids
            and (formulation.id, JourneyStage.REFLECT) not in declined
        ):
            journey = new_journey(user_id, formulation.id, JourneyStage.REFLECT, now)
            curiosity = invitation_curiosity(journey, formulation, now, ask_again=False)
            if curiosity is not None:
                return PlannedInvitation(journey, curiosity, is_new_journey=True)
    return None


class JourneyInviter:
    """Writes the stage invitation due for a User, at Conversation end.

    It runs after the Curiosity step, once the Formulations' statuses are
    up to date.
    """

    def __init__(self, repositories: Repositories, clock: Clock) -> None:
        """Set up the inviter.

        Args:
            repositories: Where Journeys, Formulations and Curiosities are
                stored.
            clock: Tells the current time.
        """
        self._repositories = repositories
        self._clock = clock

    def invite(self, snapshot: UserSnapshot) -> None:
        """Write the one stage invitation due for a User, if any.

        Args:
            snapshot: The User whose Conversation ended.
        """
        if not snapshot.tier.includes(Tier.REFLECT):
            return
        repositories = self._repositories
        user_id = snapshot.user.id
        store = repositories.formulations
        counts_by_id = count_evidence_by_formulation(store.list_assessed(user_id))
        formulations = store.list_for_user(user_id)
        planned = plan_invitation(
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
            [
                curiosity
                for curiosity in repositories.curiosities.list_journey_invitations(
                    user_id
                )
                if curiosity.state != CuriosityState.CLOSED
            ],
            limits_from(snapshot.settings),
            self._clock.now(),
            repositories.journeys.list_declined(user_id),
        )
        if planned is None:
            return
        if planned.is_new_journey:
            repositories.journeys.save(planned.journey)
        repositories.curiosities.save_changes(
            CuriosityChanges(added=[planned.curiosity], updated=[], reactions={})
        )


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


def describe_offered_step(
    number: int,
    offered: OfferedStep,
    formulation: Formulation | None,
    knowledge: str,
    life_map_known: str,
    time_zone: str | None,
) -> str:
    """Write one Journey step as the Reply Plan reads it.

    Args:
        number: The number the Reply Plan takes it by.
        offered: The step.
        formulation: The Journey's Formulation; None for none.
        knowledge: The Formulation's knowledge, gated by Tier; "" for none.
        life_map_known: What Zeph knows of their life, by area; "" for
            nothing.
        time_zone: The User's IANA time zone, for an agreed time.

    Returns:
        E.g. "[1] Reflect, step Meaning, on the possible reason: ... Goal:
        ...", with whether its agreed time has come (or came during a
        pause), is still to come, or it may be taken only if they raise it,
        then the knowledge and the Life Map.
    """
    about = f", on the possible reason: {formulation.hypothesis}" if formulation else ""
    if offered.upcoming_at is not None:
        notes = [upcoming_note(offered.upcoming_at, time_zone)]
    else:
        notes = [
            note
            for note, applies in (
                (ASK_NEW_TIME, offered.ask_new_time),
                (FOLLOW_UP_DUE, offered.follow_up_due and not offered.ask_new_time),
                (ONLY_IF_THEY_RAISE, offered.only_if_they_raise),
            )
            if applies
        ]
    lines = [
        f"[{number}] {offered.journey.stage.value.capitalize()}, step "
        f"{STEP_NAMES[offered.step.step]}{about}. Goal: {offered.step.goal}"
        + "".join(f" {note}" for note in notes)
    ]
    if knowledge:
        lines.append(f"The knowledge it rests on:\n{knowledge}")
    if life_map_known:
        lines.append(f"What Zeph knows of their life, by area:\n{life_map_known}")
    return "\n".join(lines)


def describe_journey_steps(
    steps: JourneySteps,
    settings_lines: Mapping[str, Sequence[str]],
    invitation_offered: bool,
) -> str:
    """Write the Journey section of the Reply Plan's input.

    Args:
        steps: The Journey steps offered.
        settings_lines: The invitation lines, by moment: "start_reflect" and
            "follow_up_time".
        invitation_offered: Whether a stage invitation Curiosity is due or
            being followed up in this reply.

    Returns:
        The section with a blank line before it: the steps, then the
        example lines for inviting and for picking a time; "" when there is
        neither a step nor an invitation.
    """
    if not steps.offered and not invitation_offered:
        return ""
    parts: list[str] = []
    if steps.offered:
        parts.append(
            f"{JOURNEY_STEPS_HEADER}\n" + "\n\n".join(steps.descriptions.values())
        )
    if invitation_offered:
        parts.append(
            "Example lines for a stage invitation (a Curiosity above): never "
            "say them word for word; word it in your own voice, in their "
            "spirit:\n"
            + "\n".join(f"- {line}" for line in settings_lines["start_reflect"])
        )
    parts.append(
        "If they say not now to a Journey, ask when would suit them, a day "
        "and time, in the spirit of:\n"
        + "\n".join(f"- {line}" for line in settings_lines["follow_up_time"])
    )
    return "\n\n" + "\n\n".join(parts)


def invitation_lines(snapshot: UserSnapshot) -> dict[str, list[str]]:
    """Read the invitation lines the Reply Plan is shown.

    Args:
        snapshot: The User being answered.

    Returns:
        The example lines, by moment.
    """
    return {
        "start_reflect": snapshot.settings.get(INVITATION_LINES_START_REFLECT),
        "follow_up_time": snapshot.settings.get(INVITATION_LINES_FOLLOW_UP_TIME),
    }


def journey_aim(form_aim: LearningAim | None, offered: OfferedStep) -> LearningAim:
    """Make the Learning Aim of a Journey step the Reply Plan took.

    Args:
        form_aim: The aim the model wrote; kept when it is already a Journey
            aim, so what it learned so far stays.
        offered: The step taken.

    Returns:
        A Journey aim pointing at the step, the step's goal its aim unless
        the model gave a Journey aim of its own.
    """
    if form_aim is not None and form_aim.purpose == LearningAimPurpose.JOURNEY:
        base = form_aim
    else:
        base = LearningAim(
            aim=offered.step.goal,
            source=LearningAimSource.CONVERSATION,
            status=LearningAimStatus.LEARNING,
        )
    return replace(
        base,
        purpose=LearningAimPurpose.JOURNEY,
        life_area=None,
        formulation_id=None,
        curiosity_id=None,
        curiosity_question="",
        thread_id=None,
        thread_title="",
        journey_step_id=offered.step.id,
    )


def apply_taken_step(form: ReplyPlanForm, steps: JourneySteps) -> ReplyPlanForm:
    """Hold the form's Journey step to the steps shown, and make it the Learning Aim.

    Args:
        form: The form, as read.
        steps: The steps the Reply Plan was shown.

    Returns:
        The form with no Journey step when it took one it wasn't shown, or
        one it may take only if the User raises it when they didn't; else
        with the step's Learning Aim.
    """
    taken = form.journey_step
    if taken is None:
        return form
    offered = steps.find(taken.journey_step_id)
    if offered is None or (offered.only_if_they_raise and not taken.raised_by_user):
        return replace(form, journey_step=None)
    return replace(form, learning_aim=journey_aim(form.learning_aim, offered))


def format_journey_step_for_reply(
    taken: TakenJourneyStep | None, steps: JourneySteps
) -> str:
    """Write the Journey step the reply takes, for the reply's instructions.

    Args:
        taken: The step the Reply Plan took; None for none.
        steps: The steps it was shown.

    Returns:
        What to ask toward and how, as part of the plan; "" for none.
    """
    if taken is None:
        return ""
    offered = steps.find(taken.journey_step_id)
    if offered is None:
        return ""
    return (
        "Move a Journey forward in this reply, gently, at this opening: ask "
        "toward this goal with one easy question tied to what they just said, "
        "the way a curious friend would, never a lecture or a label. If they are "
        "putting it off or picking a day and time, just agree the time warmly and "
        f"ask nothing more about it now. It is part of the plan: {offered.step.goal}"
    )


def read_taken_step(value: object, steps: JourneySteps) -> TakenJourneyStep | None:
    """Read the form's `journey_step` field.

    Args:
        value: The field's value, e.g. {"number": 1, "raised_by_user":
            false}.
        steps: The steps the Reply Plan was shown, by number.

    Returns:
        The step taken; None for none, or a number not shown.
    """
    if not isinstance(value, dict):
        return None
    number = value.get("number")
    if isinstance(number, bool) or not isinstance(number, int):
        return None
    offered = steps.offered.get(number)
    if offered is None:
        return None
    return TakenJourneyStep(
        journey_step_id=offered.step.id,
        raised_by_user=value.get("raised_by_user") is True,
    )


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


def journey_cap_reached(
    repositories: Repositories, snapshot: UserSnapshot, now: datetime
) -> bool:
    """Say whether Zeph has used up its Journey asks for the week.

    Args:
        repositories: Where Journey asks and invitations are stored.
        snapshot: The User.
        now: The current time.

    Returns:
        True at or over the Admin-set weekly cap.
    """
    store = repositories.journeys
    since = now - WEEK
    return weekly_cap_reached(
        zeph_asks_this_week(
            store.list_asks_since(snapshot.user.id, since),
            repositories.curiosities.list_invitations_raised_since(
                snapshot.user.id, since
            ),
            now,
        ),
        limits_from(snapshot.settings).asks_per_week,
    )


def may_invite_now(
    repositories: Repositories, snapshot: UserSnapshot, now: datetime
) -> bool:
    """Say whether a reply may ask a stage invitation now.

    Args:
        repositories: Where Journey asks and invitations are stored.
        snapshot: The User being answered.
        now: The current time.

    Returns:
        False when their Tier doesn't include Reflect or Zeph has used up
        its Journey asks for the week.
    """
    return snapshot.tier.includes(Tier.REFLECT) and not journey_cap_reached(
        repositories, snapshot, now
    )


class JourneySteering:
    """Lists the Journey steps each reply may take, and keeps the one it took."""

    def __init__(
        self, repositories: Repositories, embedder: Embedder, clock: Clock
    ) -> None:
        """Set up the steering.

        Args:
            repositories: Where Journeys, Formulations, knowledge and the
                Life Map are stored.
            embedder: Embeds the latest message and each step, to order the
                steps by closeness in meaning.
            clock: Tells the current time.
        """
        self._repositories = repositories
        self._embedder = embedder
        self._clock = clock

    def next_steps(
        self, snapshot: UserSnapshot, struggling: bool, means: str
    ) -> JourneySteps:
        """List the Journey steps the Reply Plan may take now, in order.

        Args:
            snapshot: The User being answered.
            struggling: Whether the Understanding found them struggling:
                then none is offered.
            means: What the Understanding says their latest message means.

        Returns:
            The steps, numbered from 1, most to weigh first, each with what
            the Reply Plan is shown; none when there are none.
        """
        if struggling:
            return NO_JOURNEY_STEPS
        user_id = snapshot.user.id
        journeys = self._repositories.journeys.list_for_user(user_id)
        if not journeys:
            return NO_JOURNEY_STEPS
        now = self._clock.now()
        offered = steps_to_offer(
            journeys,
            snapshot.tier,
            now,
            struggling,
            journey_cap_reached(self._repositories, snapshot, now),
            snapshot.user.check_ins.is_paused_at(now),
        )
        if not offered:
            return NO_JOURNEY_STEPS
        formulations = formulations_by_id(self._repositories, user_id)
        ordered = order_steps(offered, self._closeness(offered, formulations, means))
        knowledge = self._knowledge(snapshot, ordered, formulations)
        life_map_known = self._life_map_known(user_id)
        numbered = dict(enumerate(ordered, start=1))
        return JourneySteps(
            offered=numbered,
            descriptions={
                number: describe_offered_step(
                    number,
                    item,
                    formulation_of(item.journey, formulations),
                    knowledge.get(item.journey.id, ""),
                    life_map_known,
                    snapshot.user.time_zone,
                )
                for number, item in numbered.items()
            },
        )

    def record_taken(
        self,
        snapshot: UserSnapshot,
        conversation_id: UUID,
        taken: TakenJourneyStep | None,
        steps: JourneySteps,
    ) -> None:
        """Keep the step a reply took: the ask, the step in progress, a pause lifted.

        A step Zeph brought up because its agreed time had come is also kept
        as a Follow-up woven into the reply, so it isn't sent on its own and
        Check-ins don't ask it again. Both are saved only if the step's time
        is still the one read: if the scheduled job sent it meanwhile, that
        Follow-up stands and nothing more is saved.

        Args:
            snapshot: The User the reply went to.
            conversation_id: The Conversation it was sent in.
            taken: The step the Reply Plan took; None for none.
            steps: The steps it was shown.
        """
        if taken is None:
            return
        offered = steps.find(taken.journey_step_id)
        if offered is None:
            return
        now = self._clock.now()
        self._repositories.journeys.record_ask(
            snapshot.user.id,
            JourneyAsk(
                journey_step_id=offered.step.id,
                conversation_id=conversation_id,
                asked_at=now,
                raised_by=raiser_for(offered, taken.raised_by_user),
            ),
        )
        journey = start_step(offered.journey, offered.step.id, now)
        if taken.raised_by_user:
            journey = apply_user_raised(journey, now)
        store = self._repositories.journeys
        if not is_woven_follow_up(offered, taken.raised_by_user):
            store.save(journey)
            return
        follow_up = new_follow_up(
            offered.journey,
            offered.step,
            formulation_of(
                offered.journey,
                formulations_by_id(self._repositories, snapshot.user.id),
            ),
            now,
            conversation_id=conversation_id,
        )
        if offered.step.scheduled_at is not None:
            store.add_follow_up(follow_up, journey, offered.step.scheduled_at)

    def _closeness(
        self,
        offered: Sequence[OfferedStep],
        formulations: Mapping[UUID, Formulation],
        means: str,
    ) -> dict[UUID, float]:
        """Work out how close each step is in meaning to the latest message.

        With one step, or nothing the message means, nothing is embedded. A
        failed embedding orders by the other rules alone.

        Args:
            offered: The steps.
            formulations: The User's Formulations, by ID.
            means: What the latest message means.

        Returns:
            Each step's closeness, by step ID; empty when not worked out.
        """
        if len(offered) < 2 or not means.strip():
            return {}
        texts = []
        for item in offered:
            formulation = formulation_of(item.journey, formulations)
            about = formulation.hypothesis if formulation else ""
            texts.append(f"{about} {item.step.goal}".strip())
        try:
            message = self._embedder.embed_query(means)
            passages = self._embedder.embed_passages(texts)
        except Exception:
            logger.exception("Could not embed the Journey steps; ordering without")
            return {}
        return {
            item.step.id: closeness(message, passage)
            for item, passage in zip(offered, passages, strict=True)
        }

    def _knowledge(
        self,
        snapshot: UserSnapshot,
        offered: Sequence[OfferedStep],
        formulations: Mapping[UUID, Formulation],
    ) -> dict[UUID, str]:
        """Write each step's knowledge: its Formulation's entry, gated by Tier.

        Args:
            snapshot: The User being answered.
            offered: The steps.
            formulations: The User's Formulations, by ID.

        Returns:
            The knowledge text, by Journey ID; a Journey whose entry is no
            longer published has none.
        """
        version_by_journey = {
            item.journey.id: formulation.knowledge_version_id
            for item in offered
            if (formulation := formulation_of(item.journey, formulations)) is not None
        }
        if not version_by_journey:
            return {}
        entries = {
            entry.version_id: entry
            for entry in self._repositories.knowledge_base.published(
                list(dict.fromkeys(version_by_journey.values()))
            )
        }
        return {
            journey_id: format_knowledge_entry(
                entries[version_id], snapshot.tier, Tier.REFLECT
            )
            for journey_id, version_id in version_by_journey.items()
            if version_id in entries
        }

    def _life_map_known(self, user_id: UUID) -> str:
        """Write what Zeph knows of the User's life, by area, for the Meaning step.

        Args:
            user_id: The User.

        Returns:
            One line per life area written so far; "" for none.
        """
        names = {
            details.area: details.name
            for details in list_life_areas(self._repositories)
        }
        return "\n".join(
            f"- {names.get(entry.area, entry.area.value)}: {entry.known}"
            for entry in self._repositories.life_map.list_for_user(user_id)
            if entry.known.strip()
        )
