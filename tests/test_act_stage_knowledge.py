import json
import shutil
from pathlib import Path

from sqlalchemy import text

from companion.adapters.postgres.approved_knowledge import load_approved_knowledge
from companion.main import APPROVED_KNOWLEDGE_DIR
from tests.fakes import stage_plan_answer, understanding_answer
from tests.knowledge_base_helpers import add_knowledge, knowledge_version
from tests.test_act_stage_planner import flagged, picked
from tests.test_act_steps import act_steps, acting, at_act_step, take_act_step, world
from tests.test_journeys import World, rows
from tests.test_reflect_stage_knowledge import (
    published_version_of,
    rest_on_rejection_sensitivity,
)

__all__ = ["world"]

GOAL = "tell a friend when something bugs me"
SELF_COMPASSION = "Self-compassion"
REACHING_OUT = "Reaching out (it's welcomed more than you think)"
POINT = (
    "Offer Self-compassion as one thing to try: when a friend's silence "
    "stings, talk to themselves the way they'd talk to a friend. Ask if that "
    "feels doable this week."
)
ITEMS = (
    "rejection-sensitivity",
    "self-compassion",
    "reaching-out",
    "assertive-communication",
    "behavioural-experiments",
    "affect-labelling",
    "unconditional-self-acceptance",
    "three-kinds-of-friendship",
)


def publish_real_items(world: World, folder: Path) -> None:
    """Publish the app's own items for the example, with their links among them."""
    (folder / "items").mkdir()
    shutil.copy(APPROVED_KNOWLEDGE_DIR / "frameworks.json", folder)
    for slug in ITEMS:
        source = APPROVED_KNOWLEDGE_DIR / "items" / f"{slug}.json"
        item = json.loads(source.read_text())
        item["links"] = {
            kind: [linked for linked in slugs if linked in ITEMS]
            for kind, slugs in item["links"].items()
        }
        (folder / "items" / f"{slug}.json").write_text(json.dumps(item))
    load_approved_knowledge(world.engine, folder, world.embedder)


def set_goal(world: World, goal: str = GOAL) -> None:
    """Give the Act Journey's Change Plan the example's change goal."""
    with world.engine.begin() as connection:
        connection.execute(text("UPDATE change_plans SET goal = :goal"), {"goal": goal})


def picking_on_rejection_sensitivity(world: World, tmp_path: Path) -> None:
    """An Act Journey at Pick a practice, on Rejection sensitivity, with a goal."""
    acting(world)
    publish_real_items(world, tmp_path)
    rest_on_rejection_sensitivity(world)
    at_act_step(world, "pick_a_practice")
    set_goal(world)


def practices_shown(shown: str) -> str:
    """The part of the planner's input that lists the practices."""
    return shown.split("Practices you may use")[1].split("Moves you may make")[0]


def test_the_planner_sees_the_linked_practices_then_ones_matched_to_the_goal(
    world: World, tmp_path: Path
) -> None:
    picking_on_rejection_sensitivity(world, tmp_path)

    shown = practices_shown(take_act_step(world, "ok what could I try"))

    linked = shown.split("[3] ")[0]
    assert f"] {SELF_COMPASSION} (practice, knowledge version " in linked
    assert f"] {REACHING_OUT} (practice, knowledge version " in linked
    assert "[3] " in shown and "[4] " in shown
    assert "[5]" not in shown
    assert "(concept" not in shown
    assert "(construct" not in shown
    assert "When it fits: " in shown
    assert "Not right when:" in shown


def test_the_goal_finds_a_practice_and_the_latest_message_does_not(
    world: World, tmp_path: Path
) -> None:
    picking_on_rejection_sensitivity(world, tmp_path)
    add_knowledge(
        world.engine,
        world.embedder,
        knowledge_version(
            "Speak up kindly",
            "Tell a friend when something bugs me, kindly and early.",
            type="practice",
        ),
    )
    add_knowledge(
        world.engine,
        world.embedder,
        knowledge_version(
            "Juggling drill",
            "Juggling oranges juggling oranges juggling oranges.",
            type="practice",
        ),
    )

    shown = practices_shown(take_act_step(world, "juggling oranges juggling oranges"))

    assert "Speak up kindly (practice" in shown
    assert "Juggling drill" not in shown


def test_the_reply_gets_the_planners_point_and_never_say_lines_only(
    world: World, tmp_path: Path
) -> None:
    picking_on_rejection_sensitivity(world, tmp_path)

    take_act_step(
        world,
        "ok what could I try",
        plan=stage_plan_answer(
            "Offer self-compassion as one thing to try.",
            knowledge=[1],
            knowledge_point=POINT,
        ),
    )

    told = world.chat_model.calls[-1].instructions
    *_, plan = rows(world, "SELECT form FROM stage_plans ORDER BY made_at")
    [chosen] = rows(
        world,
        "SELECT v.definition, v.limitations FROM knowledge_versions v "
        f"WHERE v.id = '{plan['form']['knowledge'][0]}'",
    )
    assert POINT in told
    assert "without changing what it says" in told
    assert f"- {chosen['limitations'][0]}" in told
    assert chosen["definition"] not in told
    assert "Knowledge passages" not in told
    assert plan["form"]["knowledge_point"] == POINT


def test_a_point_naming_a_practice_is_dropped_while_they_struggle(
    world: World, tmp_path: Path
) -> None:
    picking_on_rejection_sensitivity(world, tmp_path)
    world.chat_model.script_understanding(understanding_answer(distress="overwhelmed"))

    take_act_step(
        world,
        "ok what could I try",
        plan=stage_plan_answer(
            "Stay with them.",
            knowledge=[1],
            knowledge_point=POINT,
            point_names_idea=True,
        ),
    )

    assert POINT not in world.chat_model.calls[-1].instructions


def test_a_matched_practice_they_pick_is_kept(world: World, tmp_path: Path) -> None:
    picking_on_rejection_sensitivity(world, tmp_path)
    version_id = add_knowledge(
        world.engine,
        world.embedder,
        knowledge_version(
            "Speak up kindly",
            "Tell a friend when something bugs me, kindly and early.",
            type="practice",
        ),
    )

    take_act_step(
        world,
        "the speak up one sounds good",
        plan=flagged(),
        check=picked("Speak up kindly", "the speak up one sounds good"),
    )

    [change_plan] = rows(world, "SELECT * FROM change_plans")
    assert change_plan["practice_version_id"] == version_id
    assert act_steps(world)["pick_a_practice"]["status"] == "reached"


def test_a_later_step_thinks_with_the_chosen_practice_then_matched_ones(
    world: World, tmp_path: Path
) -> None:
    acting(world)
    publish_real_items(world, tmp_path)
    rest_on_rejection_sensitivity(world)
    chosen = published_version_of(world, "assertive-communication")
    at_act_step(world, "plan", practice=chosen)
    set_goal(world)

    shown = practices_shown(take_act_step(world, "ok when should I do it"))

    assert "[1] Asking and saying no clearly (practice" in shown
    assert "[4]" not in shown
    assert "(concept" not in shown
