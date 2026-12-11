import shutil
from pathlib import Path

from sqlalchemy import text

from companion.adapters.postgres.approved_knowledge import load_approved_knowledge
from companion.adapters.postgres.knowledge_base_seed import VersionStatus
from companion.main import APPROVED_KNOWLEDGE_DIR
from tests.fakes import stage_plan_answer, understanding_answer
from tests.knowledge_base_helpers import add_knowledge, knowledge_version
from tests.test_journeys import World, rows, take_step
from tests.test_reflect_steps import item_id_of, ready, world

__all__ = ["world"]

FRIENDS_SAID = "friends should ask about my life, so they're not real friends"
LATEST = "my friends never ask how my life is going, real friends would"
ACCEPTANCE = "Unconditional self-acceptance"
FRIENDSHIP = "Three kinds of friendship"
POINT = (
    "Ask whether their worth feels like it rides on friends asking about "
    "them. Share it as one way of seeing, never as a lesson."
)
NAMING_POINT = "Tell them this is Unconditional self-acceptance, a known idea."
ITEMS = (
    "rejection-sensitivity",
    "perfectionism",
    "shame-and-guilt",
    "impostor-phenomenon",
    "unconditional-self-acceptance",
    "three-kinds-of-friendship",
)


def publish_real_items(world: World, folder: Path) -> None:
    """Publish the app's own items for the example, with their links."""
    (folder / "items").mkdir()
    shutil.copy(APPROVED_KNOWLEDGE_DIR / "frameworks.json", folder)
    for slug in ITEMS:
        shutil.copy(APPROVED_KNOWLEDGE_DIR / "items" / f"{slug}.json", folder / "items")
    load_approved_knowledge(world.engine, folder, world.embedder)


def published_version_of(world: World, slug: str) -> str:
    """The published version of an item, by slug."""
    [row] = rows(
        world,
        "SELECT v.id FROM knowledge_versions v JOIN knowledge_items i "
        f"ON i.id = v.knowledge_item_id WHERE i.slug = '{slug}' "
        "AND v.status = 'published'",
    )
    return str(row["id"])


def rest_on_rejection_sensitivity(world: World) -> None:
    """Point the Journey's Formulation at the Rejection sensitivity item."""
    with world.engine.begin() as connection:
        connection.execute(
            text("UPDATE formulations SET knowledge_version_id = :version"),
            {"version": published_version_of(world, "rejection-sensitivity")},
        )


def friends_journey(world: World, tmp_path: Path) -> None:
    """A Reflect Journey on Rejection sensitivity, its quote about friends."""
    ready(world, "origins", meaning=FRIENDS_SAID)
    publish_real_items(world, tmp_path)
    rest_on_rejection_sensitivity(world)


def concepts_shown(shown: str) -> str:
    """The part of the planner's input that lists the concepts."""
    return shown.split("Concepts you may think with")[1].split("Moves you may make")[0]


def test_the_planner_thinks_with_the_linked_concept_and_one_matched_to_the_quotes(
    world: World, tmp_path: Path
) -> None:
    friends_journey(world, tmp_path)

    shown = concepts_shown(take_step(world, LATEST))

    assert f"[1] {ACCEPTANCE} (concept, knowledge version " in shown
    assert f"[2] {FRIENDSHIP} (concept, knowledge version " in shown
    assert "When it fits: When someone judges their whole self" in shown
    assert "When it fits: When a person is puzzled, sad or guilty" in shown
    assert "Rejection sensitivity (construct" not in shown
    assert "[4]" not in shown


def test_at_most_two_matched_concepts_and_never_another_type_or_a_draft(
    world: World, tmp_path: Path
) -> None:
    friends_journey(world, tmp_path)
    for number in range(3):
        add_knowledge(
            world.engine,
            world.embedder,
            knowledge_version(
                f"Friendship lens {number}",
                f"When friends never ask about your life: real friends? {number}",
                type="concept",
            ),
        )
    add_knowledge(
        world.engine,
        world.embedder,
        knowledge_version(
            "Friends mind-reading",
            "Sure real friends would ask about my life, so they never cared.",
            type="mechanism",
        ),
    )
    draft = add_knowledge(
        world.engine,
        world.embedder,
        knowledge_version(
            "Draft friendship idea",
            "Real friends ask about your life.",
            type="concept",
        ),
        status=VersionStatus.DRAFT,
    )
    with world.engine.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO knowledge_links (from_item_id, to_item_id, kind) "
                "VALUES (:draft, (SELECT id FROM knowledge_items "
                "WHERE slug = 'rejection-sensitivity'), 'pairs_with')"
            ),
            {"draft": item_id_of(world, draft)},
        )

    shown = concepts_shown(take_step(world, LATEST))

    assert f"[1] {ACCEPTANCE} (concept" in shown
    assert "[2] " in shown and "[3] " in shown
    assert "[4]" not in shown
    assert "Friends mind-reading" not in shown
    assert "Draft friendship idea" not in shown


def test_the_reply_gets_the_planners_point_and_never_say_lines_only(
    world: World, tmp_path: Path
) -> None:
    friends_journey(world, tmp_path)

    take_step(
        world,
        LATEST,
        plan=stage_plan_answer(
            "Ask what a real friend would do.", knowledge=[1], knowledge_point=POINT
        ),
    )

    told = world.chat_model.calls[-1].instructions
    [acceptance] = rows(
        world,
        "SELECT v.definition, v.limitations FROM knowledge_versions v "
        "JOIN knowledge_items i ON i.id = v.knowledge_item_id "
        "WHERE i.slug = 'unconditional-self-acceptance'",
    )
    assert POINT in told
    assert "without changing what it says" in told
    assert f"- {acceptance['limitations'][0]}" in told
    assert acceptance["definition"] not in told
    assert "Knowledge passages" not in told
    *_, plan = rows(world, "SELECT form FROM stage_plans ORDER BY made_at")
    assert plan["form"]["knowledge_point"] == POINT
    assert plan["form"]["knowledge"] == [
        published_version_of(world, "unconditional-self-acceptance")
    ]


def test_the_next_plan_sees_its_earlier_knowledge_point(
    world: World, tmp_path: Path
) -> None:
    friends_journey(world, tmp_path)
    take_step(
        world,
        LATEST,
        plan=stage_plan_answer("Ask.", knowledge=[1], knowledge_point=POINT),
    )

    shown = take_step(world, "hmm maybe")

    assert f"Knowledge point: {POINT}" in shown


def test_the_journey_quotes_alone_find_a_matched_concept(
    world: World, tmp_path: Path
) -> None:
    friends_journey(world, tmp_path)

    shown = concepts_shown(take_step(world, "hmm maybe"))

    assert f"[1] {ACCEPTANCE} (concept" in shown
    assert f"[2] {FRIENDSHIP} (concept" in shown


def test_a_point_naming_an_idea_is_dropped_while_they_struggle(
    world: World, tmp_path: Path
) -> None:
    friends_journey(world, tmp_path)
    world.chat_model.script_understanding(understanding_answer(distress="overwhelmed"))

    take_step(
        world,
        LATEST,
        plan=stage_plan_answer(
            "Stay with them.",
            knowledge=[1],
            knowledge_point=NAMING_POINT,
            point_names_idea=True,
        ),
    )

    assert NAMING_POINT not in world.chat_model.calls[-1].instructions


def test_when_they_ask_where_it_comes_from_the_reply_gets_the_claim_and_source(
    world: World, tmp_path: Path
) -> None:
    friends_journey(world, tmp_path)

    take_step(
        world,
        "where does that idea come from?",
        plan=stage_plan_answer(
            "Say where the idea comes from, plainly.",
            knowledge=[1],
            knowledge_point="Explain where the idea comes from.",
            point_names_idea=True,
            knowledge_claims=["1.1", "2.1"],
        ),
    )

    told = world.chat_model.calls[-1].instructions
    [claim] = rows(
        world,
        "SELECT c.statement FROM knowledge_claims c JOIN knowledge_versions v "
        "ON v.id = c.knowledge_version_id JOIN knowledge_items i "
        "ON i.id = v.knowledge_item_id WHERE i.slug = "
        "'unconditional-self-acceptance' "
        "ORDER BY c.type, c.created_at, c.id LIMIT 1",
    )
    assert f"- {claim['statement']} (how sure: " in told
    assert "Sources: " in told
