import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import datetime
from uuid import UUID, uuid4

from companion.core.formulation_rules import (
    count_evidence_by_formulation,
    counts_for,
    is_open,
    limits_from,
    plan_statuses,
)
from companion.core.journey_rules import end_journey, plain_name_of
from companion.core.life_threads import read_text
from companion.core.models import (
    ChatLine,
    ChatRole,
    EvidenceStance,
    Formulation,
    FormulationChanges,
    FormulationEvidence,
    FormulationStatus,
    Journey,
    JourneyStatus,
    ModelStep,
    PlatformSettings,
    UserSnapshot,
)
from companion.core.platform_settings import (
    FORMULATION_MODEL,
    FORMULATION_THINKING,
    thinking_to_use,
)
from companion.core.ports import Clock, Repositories
from companion.core.usage import UsageRecordingChatModel

MOST_QUOTES_PER_FORMULATION = 5
MERGE_PROMPT = """\
You help keep one Formulation per theme and scope for a person who talks
with Zeph, an AI companion. A Formulation is a careful hypothesis on why
they keep responding the way they do. Over time the same idea was written
more than once, under different Patterns and different names.

You are given their open Formulations, numbered. Each has its plain name,
hypothesis, scope (where in their life it applies, when written), reasoning
and their own words that support it.

Group the Formulations that are the same thing: the same idea about why
they respond as they do, in the same part of their life. Read their words
to tell the scope when it isn't written.
- The same theme in a different part of their life is not the same thing
  (their friend group and their girlfriend), unless the cause is clearly
  the same in both.
- How they treat Zeph is its own part of their life: never group it with
  the people in their life.
- Two ideas that are linked but different (expecting friends to match
  their effort, and reading a friend's pullback as not being wanted) are
  not the same thing.
When unsure, leave them apart.

Answer with JSON only, in exactly this shape:
{
  "groups": [
    {"formulations": [<number>, <number>],
     "theme": "a few plain words",
     "scope": "where in their life it applies"}
  ]
}
Give only groups of 2 or more. A Formulation is in at most one group. With
no duplicates, answer {"groups": []}."""


@dataclass(frozen=True)
class ProposedGroup:
    """Open Formulations the merge model says have the same theme and scope.

    Attributes:
        formulations: The Formulations, at least 2.
        theme: The theme, as the model named it.
        scope: Where in their life it applies, as the model wrote it.
    """

    formulations: tuple[Formulation, ...]
    theme: str
    scope: str


@dataclass(frozen=True)
class MergeGroup:
    """Open Formulations with the same theme and scope, and how they merge.

    Attributes:
        kept: The one kept: the most supporting Observations, the oldest
            on a tie.
        merged: The others, to Set aside as merged into the kept one.
        journeys_to_end: The merged ones' Journeys that haven't ended.
        theme: The theme, as the model named it.
        scope: Where in their life it applies, as the model wrote it.
        supporting_by_id: How many Observations support each of the
            User's Formulations, by ID.
    """

    kept: Formulation
    merged: tuple[Formulation, ...]
    journeys_to_end: tuple[Journey, ...]
    theme: str
    scope: str
    supporting_by_id: Mapping[UUID, int]


def read_groups(
    answer: str, by_number: Mapping[int, Formulation]
) -> list[ProposedGroup]:
    """Read the merge model's JSON answer.

    A number it wasn't shown, or one already in an earlier group, is
    skipped; a group left with fewer than 2 is dropped.

    Args:
        answer: The model's answer; text around the JSON object is ignored.
        by_number: The open Formulations it was shown, by number.

    Returns:
        Each group; none if it can't be read.
    """
    start, end = answer.find("{"), answer.rfind("}")
    if start == -1 or end < start:
        return []
    try:
        parsed = json.loads(answer[start : end + 1])
    except json.JSONDecodeError:
        return []
    groups = parsed.get("groups") if isinstance(parsed, dict) else None
    taken: set[int] = set()
    read: list[ProposedGroup] = []
    for group in groups if isinstance(groups, list) else []:
        if not isinstance(group, dict):
            continue
        numbers = group.get("formulations")
        picked = [
            number
            for number in dict.fromkeys(numbers if isinstance(numbers, list) else [])
            if isinstance(number, int)
            and not isinstance(number, bool)
            and number in by_number
            and number not in taken
        ]
        if len(picked) < 2:
            continue
        taken.update(picked)
        read.append(
            ProposedGroup(
                formulations=tuple(by_number[number] for number in picked),
                theme=read_text(group, "theme") or "",
                scope=read_text(group, "scope") or "",
            )
        )
    return read


def plan_group(
    proposed: ProposedGroup,
    supporting_by_id: Mapping[UUID, int],
    journeys: Sequence[Journey],
) -> MergeGroup:
    """Pick which of a group's Formulations is kept and what ends.

    Args:
        proposed: The group, as the model gave it.
        supporting_by_id: How many Observations support each, by ID.
        journeys: The User's Journeys.

    Returns:
        The group: the one with the most supporting Observations kept
        (the oldest on a tie), the others merged, and their Journeys that
        haven't ended.
    """
    formulations = proposed.formulations
    kept = min(
        formulations,
        key=lambda item: (-supporting_by_id.get(item.id, 0), item.created_at),
    )
    merged = tuple(item for item in formulations if item.id != kept.id)
    merged_ids = {item.id for item in merged}
    return MergeGroup(
        kept=kept,
        merged=merged,
        journeys_to_end=tuple(
            journey
            for journey in journeys
            if journey.formulation_id in merged_ids
            and journey.status != JourneyStatus.ENDED
        ),
        theme=proposed.theme,
        scope=proposed.scope,
        supporting_by_id=supporting_by_id,
    )


def moved_evidence(
    group: MergeGroup, evidence: Sequence[FormulationEvidence], now: datetime
) -> list[FormulationEvidence]:
    """Copy the merged Formulations' evidence to the kept one.

    Args:
        group: The group.
        evidence: Every evidence link of the User's Formulations.
        now: When the links are made.

    Returns:
        One new link on the kept Formulation per Observation a merged one
        has and the kept one hasn't; the first merged one's link wins.
    """
    merged_ids = {item.id for item in group.merged}
    has = {
        link.observation_id for link in evidence if link.formulation_id == group.kept.id
    }
    moved: dict[UUID, FormulationEvidence] = {}
    for link in evidence:
        if link.formulation_id not in merged_ids or link.observation_id in has:
            continue
        moved.setdefault(
            link.observation_id,
            replace(link, id=uuid4(), formulation_id=group.kept.id, created_at=now),
        )
    return list(moved.values())


def describe_member(formulation: Formulation, group: MergeGroup) -> str:
    """Write one Formulation of a merge group in plain words, for the owner.

    Args:
        formulation: The Formulation.
        group: Its group.

    Returns:
        Its plain name, status, supporting Observations and ID.
    """
    return (
        f'"{plain_name_of(formulation)}" ({formulation.status.value}, '
        f"{group.supporting_by_id.get(formulation.id, 0)} supporting, "
        f"{formulation.id})"
    )


def describe_group(group: MergeGroup) -> str:
    """Write one merge group in plain words, for the owner.

    Args:
        group: The group.

    Returns:
        The theme and scope, the one kept, each one merged into it and
        each Journey that ends.
    """
    names = {item.id: plain_name_of(item) for item in group.merged}
    journeys = [
        f'  - ends the {journey.stage.value.title()} Journey on "'
        f'{names.get(journey.formulation_id or group.kept.id, "")}" '
        f"({journey.status.value})"
        for journey in group.journeys_to_end
    ]
    return "\n".join(
        [
            f"Theme: {group.theme or 'not named'}. "
            f"Scope: {group.scope or 'not written'}.",
            f"  Keeps {describe_member(group.kept, group)}",
            *[
                f"  Merges {describe_member(item, group)} into it"
                for item in group.merged
            ],
            *(journeys or ["  - no Journey ends"]),
        ]
    )


def describe_groups(groups: Sequence[MergeGroup]) -> str:
    """Write a User's merge groups in plain words, for the owner.

    Args:
        groups: The groups.

    Returns:
        Each group; "No duplicates." with none.
    """
    return "\n".join(describe_group(group) for group in groups) or "No duplicates."


class FormulationMerger:
    """Merges a User's open Formulations that have the same theme and scope.

    Owner-run, once, when one Formulation per theme and scope ships
    (journey-manager issue 02). One model call groups the User's open
    Formulations; code keeps the one with the most supporting Observations,
    moves the others' evidence to it, Sets them aside as merged and ends
    their Journeys.
    """

    def __init__(
        self,
        repositories: Repositories,
        chat_model: UsageRecordingChatModel,
        clock: Clock,
    ) -> None:
        """Set up the merger.

        Args:
            repositories: Where Formulations, evidence and Journeys are
                stored.
            chat_model: Groups the Formulations and records the call.
            clock: Tells the current time.
        """
        self._repositories = repositories
        self._chat_model = chat_model
        self._clock = clock

    def find_groups(self, snapshot: UserSnapshot) -> list[MergeGroup]:
        """Ask which of the User's open Formulations have the same theme and scope.

        Nothing is changed. With fewer than 2 open Formulations no call is
        made.

        Args:
            snapshot: The User.

        Returns:
            Each group to merge.
        """
        user_id = snapshot.user.id
        open_formulations = [
            item
            for item in self._repositories.formulations.list_for_user(user_id)
            if is_open(item)
        ]
        if len(open_formulations) < 2:
            return []
        by_number = dict(enumerate(open_formulations, start=1))
        supporting = self.supporting_by_id(user_id, open_formulations)
        answer = self._chat_model.generate(
            snapshot=snapshot,
            step=ModelStep.FORMULATIONS,
            model=snapshot.settings.get(FORMULATION_MODEL),
            thinking=thinking_to_use(
                snapshot.settings, FORMULATION_MODEL, FORMULATION_THINKING
            ),
            instructions=MERGE_PROMPT,
            history=[
                ChatLine(
                    role=ChatRole.USER,
                    text=self._describe_formulations(user_id, by_number),
                )
            ],
        )
        journeys = self._repositories.journeys.list_for_user(user_id)
        return [
            plan_group(proposed, supporting, journeys)
            for proposed in read_groups(answer, by_number)
        ]

    def supporting_by_id(
        self, user_id: UUID, formulations: Sequence[Formulation]
    ) -> dict[UUID, int]:
        """Count some of the User's Formulations' supporting Observations.

        Args:
            user_id: The User's ID.
            formulations: Their Formulations to count.

        Returns:
            How many Observations support each, by Formulation ID.
        """
        counts = count_evidence_by_formulation(
            self._repositories.formulations.list_assessed(user_id)
        )
        return {item.id: counts_for(item, counts).supporting for item in formulations}

    def apply(
        self, user_id: UUID, groups: Sequence[MergeGroup], settings: PlatformSettings
    ) -> None:
        """Merge each group, all of it or none.

        The kept one gets the others' evidence and the group's scope when
        it has none; the others are Set aside as merged into it, for good;
        their Journeys that haven't ended end. Every status is then set
        again from the evidence, so a kept one with more support shows it
        at once.

        Args:
            user_id: The User whose Formulations they are.
            groups: The groups, from `find_groups`.
            settings: The Platform Settings, for the Formulation limits.
        """
        if not groups:
            return
        now = self._clock.now()
        evidence = self._repositories.formulations.list_evidence(user_id)
        with self._repositories.transaction() as transaction:
            repositories = transaction.repositories
            for group in groups:
                kept = replace(
                    group.kept,
                    scope=group.kept.scope or group.scope,
                    updated_at=now,
                )
                repositories.formulations.save_changes(
                    FormulationChanges(
                        updated=(kept,),
                        evidence=tuple(moved_evidence(group, evidence, now)),
                    )
                )
                repositories.formulations.update_statuses(
                    [
                        replace(
                            item,
                            status=FormulationStatus.SET_ASIDE,
                            merged_into_id=group.kept.id,
                            updated_at=now,
                        )
                        for item in group.merged
                    ]
                )
                for journey in group.journeys_to_end:
                    repositories.journeys.save(end_journey(journey, now))
        formulations = self._repositories.formulations
        changed = plan_statuses(
            formulations.list_for_user(user_id),
            count_evidence_by_formulation(formulations.list_assessed(user_id)),
            limits_from(settings),
            now,
        )
        if changed:
            formulations.update_statuses(changed)

    def _describe_formulations(
        self, user_id: UUID, by_number: Mapping[int, Formulation]
    ) -> str:
        """Write the User's open Formulations, numbered, as the model reads them.

        Args:
            user_id: The User's ID.
            by_number: Their open Formulations, by number.

        Returns:
            One block per Formulation: plain name, hypothesis, scope,
            reasoning and up to `MOST_QUOTES_PER_FORMULATION` of their
            words that support it.
        """
        said = {
            linked.observation.id: linked.observation.source_excerpt
            for linked in self._repositories.patterns.list_observations(user_id)
        }
        quotes: dict[UUID, list[str]] = {}
        for link in self._repositories.formulations.list_evidence(user_id):
            if link.stance == EvidenceStance.SUPPORTS and link.observation_id in said:
                quotes.setdefault(link.formulation_id, []).append(
                    said[link.observation_id]
                )
        blocks = []
        for number, formulation in by_number.items():
            words = list(dict.fromkeys(quotes.get(formulation.id, [])))
            quoted = "\n".join(
                f'  - "{quote}"' for quote in words[:MOST_QUOTES_PER_FORMULATION]
            )
            blocks.append(
                f"[{number}] {plain_name_of(formulation)}\n"
                f"Hypothesis: {formulation.hypothesis}\n"
                f"Scope: {formulation.scope or 'not written'}\n"
                f"Reasoning: {formulation.reasoning}\n"
                f"Their words that support it:\n{quoted or '  None.'}"
            )
        return "\n\n".join(blocks)
