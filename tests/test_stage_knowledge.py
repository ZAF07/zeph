from datetime import UTC, datetime
from uuid import UUID, uuid4

from companion.core.models import (
    Journey,
    JourneyStage,
    JourneyStatus,
    JourneyStep,
    JourneyStepName,
    JourneyStepStatus,
    KnowledgeEntry,
    KnowledgeType,
)
from companion.core.stage_knowledge import (
    STAGE_EXTRAS_CAP,
    journey_quotes,
    stage_candidates,
    stage_search_text,
)

NOW = datetime(2026, 12, 10, tzinfo=UTC)
CONCEPTS = frozenset({KnowledgeType.CONCEPT})


def entry(slug: str, type: KnowledgeType = KnowledgeType.CONCEPT) -> KnowledgeEntry:
    """A published knowledge version of an item."""
    return KnowledgeEntry(
        version_id=uuid4(),
        slug=slug,
        name=slug.replace("-", " ").capitalize(),
        type=type,
        version=1,
        framework=None,
        definition=f"What {slug} is.",
        explanation="More.",
        mechanism=None,
    )


def journey(
    formulation_id: UUID | None,
    stage: JourneyStage,
    outcomes: dict[JourneyStepName, str],
    skipped: tuple[JourneyStepName, ...] = (),
) -> Journey:
    """A Journey whose steps kept these quotes when reached."""
    journey_id = uuid4()
    steps = [
        JourneyStep(
            id=uuid4(),
            journey_id=journey_id,
            stage=stage,
            step=name,
            status=JourneyStepStatus.REACHED,
            goal="",
            updated_at=NOW,
            outcome=quote,
        )
        for name, quote in outcomes.items()
    ] + [
        JourneyStep(
            id=uuid4(),
            journey_id=journey_id,
            stage=stage,
            step=name,
            status=JourneyStepStatus.SKIPPED,
            goal="",
            updated_at=NOW,
        )
        for name in skipped
    ]
    return Journey(
        id=journey_id,
        user_id=uuid4(),
        formulation_id=formulation_id,
        stage=stage,
        status=JourneyStatus.ACTIVE,
        created_at=NOW,
        updated_at=NOW,
        steps=tuple(steps),
    )


def test_linked_concepts_come_first_then_matched_concepts() -> None:
    linked = entry("unconditional-self-acceptance")
    friendship = entry("three-kinds-of-friendship")

    candidates = stage_candidates([linked], [friendship], CONCEPTS)

    assert candidates == [linked, friendship]


def test_at_most_two_matched_concepts_are_added() -> None:
    linked = entry("unconditional-self-acceptance")
    matched = [entry(f"concept-{number}") for number in range(4)]

    candidates = stage_candidates([linked], matched, CONCEPTS)

    assert STAGE_EXTRAS_CAP == 2
    assert candidates == [linked, matched[0], matched[1]]


def test_every_linked_item_is_kept_however_many_there_are() -> None:
    linked = [entry(f"linked-{number}") for number in range(4)]
    matched = entry("matched")

    assert stage_candidates(linked, [matched], CONCEPTS) == [*linked, matched]


def test_each_item_is_shown_once() -> None:
    linked = entry("unconditional-self-acceptance")
    same_item_found_again = entry("unconditional-self-acceptance")
    friendship = entry("three-kinds-of-friendship")

    candidates = stage_candidates(
        [linked, linked], [same_item_found_again, friendship, friendship], CONCEPTS
    )

    assert candidates == [linked, friendship]


def test_a_match_of_another_type_is_never_added_nor_counted() -> None:
    linked = entry("unconditional-self-acceptance")
    mechanism = entry("should-statements", KnowledgeType.MECHANISM)
    practice = entry("loving-kindness", KnowledgeType.PRACTICE)
    concepts = [entry("three-kinds-of-friendship"), entry("dichotomy-of-control")]

    candidates = stage_candidates([linked], [mechanism, practice, *concepts], CONCEPTS)

    assert candidates == [linked, *concepts]


def test_with_nothing_linked_only_the_matches_are_offered() -> None:
    friendship = entry("three-kinds-of-friendship")

    assert stage_candidates([], [friendship], CONCEPTS) == [friendship]


def test_the_search_text_is_the_journey_quotes_then_the_latest_message() -> None:
    text = stage_search_text(
        ["friends should ask about my life", "they're not real friends"],
        ["yeah it was the same at uni"],
    )

    assert text == (
        "friends should ask about my life\n"
        "they're not real friends\n"
        "yeah it was the same at uni"
    )


def test_the_search_text_adds_a_change_goal_when_given() -> None:
    text = stage_search_text(
        ["I say yes to everything"], ["ok"], change_goal="Say no once a week"
    )

    assert text == "I say yes to everything\nSay no once a week\nok"


def test_the_search_text_leaves_out_blanks_and_repeats() -> None:
    text = stage_search_text(["  ", "same words", "same words"], ["", "hello"])

    assert text == "same words\nhello"


def test_journey_quotes_are_the_reached_steps_of_every_journey_on_the_formulation() -> (
    None
):
    formulation_id = uuid4()
    understand = journey(
        formulation_id,
        JourneyStage.UNDERSTAND,
        {
            JourneyStepName.EXPLORE: "friends should ask about my life",
            JourneyStepName.VALIDATE: "they're not real friends",
        },
    )
    reflect = journey(
        formulation_id,
        JourneyStage.REFLECT,
        {JourneyStepName.MEANING: "it's mostly with my uni friends"},
        skipped=(JourneyStepName.ORIGINS,),
    )
    other = journey(
        uuid4(), JourneyStage.UNDERSTAND, {JourneyStepName.EXPLORE: "work stuff"}
    )

    quotes = journey_quotes(reflect, [understand, other, reflect])

    assert quotes == [
        "friends should ask about my life",
        "they're not real friends",
        "it's mostly with my uni friends",
    ]


def test_a_journey_with_no_formulation_reads_only_its_own_quotes() -> None:
    goal_only = journey(
        None, JourneyStage.ACT, {JourneyStepName.CHOOSE_A_CHANGE: "say no more"}
    )
    other_goal = journey(
        None, JourneyStage.ACT, {JourneyStepName.CHOOSE_A_CHANGE: "sleep earlier"}
    )

    assert journey_quotes(goal_only, [other_goal, goal_only]) == ["say no more"]
