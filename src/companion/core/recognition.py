"""Recognition: keeps the points met and recognises a Formulation (ADR-0045).

The Step Check judges which Recognition points the User met, and code
checks each quote is their own words. This keeps them, recognises the
Formulation once all three are met since it was last shared, and when that
makes it Supported and relevant (3 or more supporting Observations), it
reaches Recognise, which ends the Understand Journey, and makes the Reflect
invitation due, as at Conversation end. The next reply sums it up.
"""

from collections.abc import Sequence
from uuid import UUID, uuid4

from companion.core.formulation_rules import count_evidence_by_formulation, counts_for
from companion.core.journey_rules import next_step
from companion.core.journeys import JourneyInviter, formulations_by_id
from companion.core.models import (
    EvidenceContext,
    Feature,
    Formulation,
    Journey,
    JourneyStage,
    JourneyStatus,
    JourneyStepName,
    RecognitionPoint,
    RecognitionPointMet,
    UserSnapshot,
)
from companion.core.ports import Clock, Repositories
from companion.core.recognition_rules import (
    points_met,
    recognise_reached,
    with_recognition,
)


class Recognition:
    """Keeps Recognition points and recognises a Formulation when they are all met."""

    def __init__(
        self,
        repositories: Repositories,
        clock: Clock,
        journey_inviter: JourneyInviter,
    ) -> None:
        """Set up recognition.

        Args:
            repositories: Where Formulations, Journeys and Recognition points
                are stored.
            clock: Tells the current time.
            journey_inviter: Makes the Reflect Journey and its invitation
                once a Formulation is recognised.
        """
        self._repositories = repositories
        self._clock = clock
        self._journey_inviter = journey_inviter

    def keep_points(
        self,
        snapshot: UserSnapshot,
        formulation: Formulation,
        conversation_id: UUID,
        kept: Sequence[tuple[RecognitionPoint, str, EvidenceContext]],
    ) -> None:
        """Keep the Recognition points met, then recognise it if they are all met.

        Args:
            snapshot: The User who met them.
            formulation: The Formulation they are about.
            conversation_id: The Conversation they were said in.
            kept: Each point met, with its quote and context, already checked
                to be their own words.
        """
        now = self._clock.now()
        self._repositories.recognition_points.add(
            [
                RecognitionPointMet(
                    id=uuid4(),
                    user_id=snapshot.user.id,
                    formulation_id=formulation.id,
                    conversation_id=conversation_id,
                    point=point,
                    quote=quote,
                    context=context,
                    met_at=now,
                )
                for point, quote, context in kept
            ]
        )
        self.recognise_if_points_met(snapshot, formulation.id)

    def recognise_if_points_met(
        self, snapshot: UserSnapshot, formulation_id: UUID
    ) -> None:
        """Recognise a Formulation whose points are all met, and reach Recognise.

        When it becomes Supported and relevant, Recognise is reached (the
        Understand Journey ends) and, while Curiosities work for the User,
        the stage invitation due is written at once.

        Args:
            snapshot: Its User.
            formulation_id: The Formulation.
        """
        user_id = snapshot.user.id
        store = self._repositories.formulations
        formulation = formulations_by_id(self._repositories, user_id).get(
            formulation_id
        )
        if formulation is None:
            return
        points = self._repositories.recognition_points.list_for_formulation(
            formulation_id
        )
        now = self._clock.now()
        recognised = with_recognition(
            formulation,
            points_met(points, formulation.shared_at),
            counts_for(
                formulation, count_evidence_by_formulation(store.list_assessed(user_id))
            ),
            now,
        )
        journey = self._understand_journey(user_id, formulation_id)
        reached = (
            recognise_reached(journey, recognised, points, now)
            if journey is not None
            else None
        )
        with self._repositories.transaction() as transaction:
            repositories = transaction.repositories
            if recognised != formulation:
                repositories.formulations.update_statuses([recognised])
            if reached is not None and reached != journey:
                repositories.journeys.save(reached)
        if (
            reached is not None
            and reached != journey
            and snapshot.works(Feature.CURIOSITIES)
        ):
            self._journey_inviter.invite(snapshot)

    def recognise_all_at_recognise(self, snapshot: UserSnapshot) -> None:
        """Recognise every Formulation whose Understand Journey is at Recognise.

        Run at Conversation end, after the Formulations' statuses are worked
        out again, so one that new Observations made Supported and relevant
        has Recognise reached too.

        Args:
            snapshot: The User whose Conversation ended.
        """
        for journey in self._repositories.journeys.list_for_user(snapshot.user.id):
            if is_at_recognise(journey) and journey.formulation_id is not None:
                self.recognise_if_points_met(snapshot, journey.formulation_id)

    def _understand_journey(
        self, user_id: UUID, formulation_id: UUID
    ) -> Journey | None:
        """Find a Formulation's open Understand Journey.

        Args:
            user_id: The User.
            formulation_id: The Formulation.

        Returns:
            The Journey; None when it has none open.
        """
        return next(
            (
                journey
                for journey in self._repositories.journeys.list_for_user(user_id)
                if journey.formulation_id == formulation_id
                and journey.stage == JourneyStage.UNDERSTAND
                and journey.status != JourneyStatus.ENDED
            ),
            None,
        )


def is_at_recognise(journey: Journey) -> bool:
    """Say whether an Understand Journey's next step is Recognise.

    Args:
        journey: The Journey.

    Returns:
        True for an Understand Journey, not ended, whose next step is
        Recognise.
    """
    step = next_step(journey)
    return (
        journey.stage == JourneyStage.UNDERSTAND
        and journey.status != JourneyStatus.ENDED
        and step is not None
        and step.step == JourneyStepName.RECOGNISE
    )
