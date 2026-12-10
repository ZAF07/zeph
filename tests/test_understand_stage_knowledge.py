import shutil
from datetime import timedelta
from pathlib import Path
from uuid import UUID

from companion.adapters.postgres.approved_knowledge import load_approved_knowledge
from companion.adapters.postgres.repositories import build_postgres_repositories
from companion.core.journey_rules import reach_step, step_of, understand_journey_for
from companion.core.models import JourneyStepName, KnowledgeType
from companion.core.stage_knowledge import stage_candidates
from companion.core.understand_planner import UNDERSTAND_EXTRA_TYPES
from companion.main import APPROVED_KNOWLEDGE_DIR
from tests.fakes import stage_plan_answer
from tests.test_formulation_sharing import seed_formulation, the_user_id
from tests.test_journeys import World, rows, world
from tests.test_reflect_stage_knowledge import published_version_of
from tests.test_stage_knowledge import entry
from tests.test_understand_stage_planner import (
    planner_sees,
    reply_told,
    say,
)

__all__ = ["world"]

NOT_REAL_FRIENDS = "friends don't ask, so they're not real friends"
UNINTERESTED = "they seem uninterested"
HIGH_EXPECTATIONS = (
    "I have high expectations of how friends should interact, they must ask, "
    "they ought to"
)
REJECTION = "Rejection sensitivity"
MIND_READING = "Mind-reading"
SHOULD = '"Should" statements'
POINT = (
    "Ask, as a could-it-be, whether part of it is reading their friends' "
    "silence as not caring, before they know what it means."
)
ITEMS = (
    "rejection-sensitivity",
    "mind-reading",
    "should-statements",
    "avoidant-attachment",
    "people-pleasing",
    "three-kinds-of-friendship",
)


def publish_real_items(world: World, folder: Path, extra: tuple[str, ...] = ()) -> None:
    """Publish the app's own items for the example, with their links."""
    (folder / "items").mkdir()
    shutil.copy(APPROVED_KNOWLEDGE_DIR / "frameworks.json", folder)
    for slug in (*ITEMS, *extra):
        shutil.copy(APPROVED_KNOWLEDGE_DIR / "items" / f"{slug}.json", folder / "items")
    load_approved_knowledge(world.engine, folder, world.embedder)


def friends_journey(
    world: World,
    tmp_path: Path,
    quotes: tuple[str, ...] = (),
    extra: tuple[str, ...] = (),
) -> UUID:
    """An Understand Journey on Rejection sensitivity, its steps reached with quotes.

    Args:
        world: The test world.
        tmp_path: A folder to publish the items from.
        quotes: One quote per step reached, from Explore on; none leaves the
            Journey at Explore.
        extra: More of the app's items to publish.

    Returns:
        The Journey's ID.
    """
    publish_real_items(world, tmp_path, extra)
    now = world.clock.now()
    shared = {"shared_at": now - timedelta(days=2)} if len(quotes) > 1 else {}
    seed_formulation(
        world.engine,
        world.clock,
        UUID(published_version_of(world, "rejection-sensitivity")),
        status="exploring" if shared else "hypothesised",
        supporting=3 if shared else 1,
        plain_name="friends not asking",
        **shared,
    )
    repositories = build_postgres_repositories(world.engine)
    [formulation] = repositories.formulations.list_for_user(the_user_id(world.engine))
    journey = understand_journey_for(formulation, now)
    assert journey is not None
    for name, quote in zip(
        (JourneyStepName.EXPLORE, JourneyStepName.SHARE), quotes, strict=False
    ):
        journey = reach_step(journey, step_of(journey, name).id, now, quote)
    repositories.journeys.save(journey)
    return journey.id


def knowledge_shown(shown: str) -> str:
    """The part of the planner's input that lists the knowledge."""
    return shown.split("Knowledge you may think with")[1].split("Moves you may make")[0]


def at_validate(world: World, tmp_path: Path, extra: tuple[str, ...] = ()) -> None:
    """The example's Journey at Validate: two quotes on its reached steps."""
    friends_journey(world, tmp_path, (NOT_REAL_FRIENDS, UNINTERESTED), extra)


def test_at_validate_the_planner_thinks_with_the_item_and_the_mechanisms_quoted(
    world: World, tmp_path: Path
) -> None:
    at_validate(world, tmp_path)

    say(world, HIGH_EXPECTATIONS, stage_plan_answer("Ask what a friend would do."))

    shown = planner_sees(world)
    assert "step Validate" in shown
    knowledge = knowledge_shown(shown)
    assert f"[1] {REJECTION} (construct, knowledge version " in knowledge
    assert f"{MIND_READING} (mechanism, knowledge version " in knowledge
    assert f"{SHOULD} (mechanism, knowledge version " in knowledge
    assert "When it fits:" in knowledge
    assert "How it works:" in knowledge
    assert "Avoidant attachment" not in knowledge
    assert "People-pleasing" not in knowledge
    assert "Three kinds of friendship" not in knowledge
    assert "[4]" not in knowledge


def test_at_most_two_mechanisms_are_added(world: World, tmp_path: Path) -> None:
    at_validate(world, tmp_path, ("catastrophising", "all-or-nothing-thinking"))

    say(
        world,
        f"{HIGH_EXPECTATIONS}, and I always expect the worst will happen",
        stage_plan_answer("Ask."),
    )

    knowledge = knowledge_shown(planner_sees(world))
    assert f"[1] {REJECTION} (construct" in knowledge
    assert "[2] " in knowledge and "[3] " in knowledge
    assert "[4]" not in knowledge


def test_from_share_on_the_reply_gets_the_point_and_never_say_lines_only(
    world: World, tmp_path: Path
) -> None:
    at_validate(world, tmp_path)

    say(
        world,
        HIGH_EXPECTATIONS,
        stage_plan_answer("Ask, could it be?", knowledge=[2], knowledge_point=POINT),
    )

    told = reply_told(world)
    chosen = rows(world, "SELECT form FROM stage_plans")[-1]["form"]["knowledge"]
    [entry] = rows(
        world,
        "SELECT v.definition, v.limitations FROM knowledge_versions v "
        f"WHERE v.id = '{chosen[0]}'",
    )
    assert POINT in told
    assert f"- {entry['limitations'][0]}" in told
    assert entry["definition"] not in told
    assert "Knowledge passages" not in told


def test_at_explore_no_knowledge_point_reaches_the_reply(
    world: World, tmp_path: Path
) -> None:
    friends_journey(world, tmp_path)

    say(
        world,
        HIGH_EXPECTATIONS,
        stage_plan_answer(
            "Ask what happened last time.", knowledge=[1], knowledge_point=POINT
        ),
    )

    assert "step Explore" in planner_sees(world)
    told = reply_told(world)
    assert POINT not in told
    assert "Knowledge passages" not in told
    [rejection] = rows(
        world,
        "SELECT v.limitations FROM knowledge_versions v "
        f"WHERE v.id = '{published_version_of(world, 'rejection-sensitivity')}'",
    )
    assert rejection["limitations"][0] not in told
    *_, plan = rows(world, "SELECT form FROM stage_plans ORDER BY made_at")
    assert plan["form"]["knowledge_point"] == POINT


def test_the_share_ask_gets_no_point_and_the_quotes_find_a_mechanism(
    world: World, tmp_path: Path
) -> None:
    friends_journey(world, tmp_path, (NOT_REAL_FRIENDS,))

    say(
        world,
        "hmm ok",
        stage_plan_answer(
            "Ask whether they want to hear the theory.",
            knowledge=[2],
            knowledge_point=POINT,
        ),
    )

    shown = planner_sees(world)
    assert "step Share" in shown
    knowledge = knowledge_shown(shown)
    assert f"[1] {REJECTION} (construct" in knowledge
    assert f"{MIND_READING} (mechanism" in knowledge
    assert POINT not in reply_told(world)


def test_candidates_are_the_item_then_at_most_two_mechanisms() -> None:
    item = entry("rejection-sensitivity", KnowledgeType.CONSTRUCT)
    matched = [
        entry("avoidant-attachment", KnowledgeType.CONSTRUCT),
        item,
        entry("three-kinds-of-friendship"),
        entry("mind-reading", KnowledgeType.MECHANISM),
        entry("should-statements", KnowledgeType.MECHANISM),
        entry("catastrophising", KnowledgeType.MECHANISM),
    ]

    chosen = stage_candidates([item], matched, UNDERSTAND_EXTRA_TYPES)

    assert [candidate.slug for candidate in chosen] == [
        "rejection-sensitivity",
        "mind-reading",
        "should-statements",
    ]
