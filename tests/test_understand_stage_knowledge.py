import json
import shutil
from datetime import timedelta
from pathlib import Path
from uuid import UUID

import pytest

from companion.adapters.postgres.approved_knowledge import load_approved_knowledge
from companion.adapters.postgres.repositories import build_postgres_repositories
from companion.core.journey_rules import reach_step, step_of, understand_journey_for
from companion.core.models import JourneyStepName
from companion.core.understand_planner import ASK_TO_SHARE_NOTE, GET_CONTEXT_NOTE
from companion.main import APPROVED_KNOWLEDGE_DIR
from tests.fakes import stage_plan_answer, understanding_answer
from tests.knowledge_base_helpers import fit_check_picks, published_names
from tests.telegram_helpers import send_to_webhook, telegram_text_update
from tests.test_formulation_sharing import seed_formulation, the_user_id
from tests.test_journeys import World, rows, world
from tests.test_reflect_stage_knowledge import published_version_of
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
FRIENDSHIP = "Three kinds of friendship"
MUSTS = "Wanting without demanding"
EXPECTATIONS = "I shouldn't be setting expectations on them"
LET_THEM_BE = "Gotta let them be who they are."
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
        (JourneyStepName.GET_CONTEXT, JourneyStepName.SHARE), quotes, strict=False
    ):
        journey = reach_step(journey, step_of(journey, name).id, now, quote)
    repositories.journeys.save(journey)
    return journey.id


def knowledge_shown(shown: str) -> str:
    """The part of the planner's input that lists the knowledge."""
    return shown.split("Knowledge you may think with")[1].split("Moves you may make")[0]


def at_explore_together(
    world: World, tmp_path: Path, extra: tuple[str, ...] = ()
) -> None:
    """The example's Journey at Validate: two quotes on its reached steps."""
    friends_journey(world, tmp_path, (NOT_REAL_FRIENDS, UNINTERESTED), extra)


def fit_check_sees(world: World) -> str:
    """What the latest Knowledge Fit Check call was given."""
    return world.chat_model.knowledge_fit_check_calls[-1].history[-1].text


def test_the_fit_check_reads_a_card_for_every_published_item(
    world: World, tmp_path: Path
) -> None:
    at_explore_together(world, tmp_path, ("musts-to-preferences",))
    world.chat_model.script_knowledge_fit_check(fit_check_picks(world.engine))

    say(world, EXPECTATIONS, stage_plan_answer("Ask what a friend would do."))

    shown = fit_check_sees(world)
    names = published_names(world.engine)
    assert len(names) == 7
    for number, name in enumerate(names, start=1):
        assert f"[{number}] {name} (" in shown
    assert f"[{len(names) + 1}]" not in shown
    assert "When it fits:" in shown
    assert "Claims:" not in shown


def test_the_planner_sees_its_own_item_then_the_picks_of_any_type(
    world: World, tmp_path: Path
) -> None:
    at_explore_together(world, tmp_path, ("musts-to-preferences",))
    world.chat_model.script_knowledge_fit_check(
        fit_check_picks(world.engine, MUSTS, FRIENDSHIP)
    )

    say(world, EXPECTATIONS, stage_plan_answer("Offer a way to see it."))

    shown = planner_sees(world)
    assert "state Explore it together" in shown
    knowledge = knowledge_shown(shown)
    assert "up to 3 items of any kind that fit what they are going through" in shown
    assert f"[1] {REJECTION} (construct, knowledge version " in knowledge
    assert f"[2] {MUSTS} (practice, knowledge version " in knowledge
    assert f"[3] {FRIENDSHIP} (concept, knowledge version " in knowledge
    assert "How it works:" in knowledge or "Claims:" in knowledge
    assert MIND_READING not in knowledge
    assert "[4]" not in knowledge


def test_the_own_item_is_shown_at_its_current_version_once_the_pinned_one_retires(
    world: World, tmp_path: Path
) -> None:
    at_explore_together(world, tmp_path)
    pinned = published_version_of(world, "rejection-sensitivity")
    item_file = tmp_path / "items" / "rejection-sensitivity.json"
    item = json.loads(item_file.read_text("utf-8"))
    item["version"]["examples"] = [
        {
            "move": "Offer a perspective",
            "user": "They never ask about me.",
            "good": "Could it be the quiet reads as not caring?",
            "bad": "You're too sensitive.",
            "why": "It offers the idea as a could-it-be.",
        }
    ]
    item_file.write_text(json.dumps(item), "utf-8")
    load_approved_knowledge(world.engine, tmp_path, world.embedder)
    current = published_version_of(world, "rejection-sensitivity")

    say(world, EXPECTATIONS, stage_plan_answer("Ask."))

    knowledge = knowledge_shown(planner_sees(world))
    assert current != pinned
    assert f"[1] {REJECTION} (construct, knowledge version {current}" in knowledge
    assert pinned not in knowledge
    [row] = rows(world, "SELECT knowledge_version_id FROM formulations")
    assert str(row["knowledge_version_id"]) == pinned


EXAMPLE = {
    "move": "Explain",
    "user": "They never ask about me.",
    "good": "A quiet friend can read as a friend who doesn't care.",
    "bad": "You're too sensitive.",
    "why": "It teaches the why and never labels them.",
}
LOOK_ALIKE = {
    "question": "Does it sting with everyone, or only with this group?",
    "tells_apart_from": "A friendship that really is one-sided",
}


def rewrite_item(tmp_path: Path, slug: str, **fields: object) -> None:
    """Change fields of a copied item's version; None removes the field."""
    item_file = tmp_path / "items" / f"{slug}.json"
    item = json.loads(item_file.read_text("utf-8"))
    for field, value in fields.items():
        if value is None:
            item["version"].pop(field, None)
        else:
            item["version"][field] = value
    item_file.write_text(json.dumps(item), "utf-8")


def test_the_planner_sees_how_to_use_each_item_and_the_reply_does_not(
    world: World, tmp_path: Path
) -> None:
    at_explore_together(world, tmp_path, ("musts-to-preferences",))
    rewrite_item(
        tmp_path,
        "rejection-sensitivity",
        examples=[EXAMPLE],
        look_alike_questions=[LOOK_ALIKE],
    )
    rewrite_item(
        tmp_path, "musts-to-preferences", examples=None, look_alike_questions=None
    )
    load_approved_knowledge(world.engine, tmp_path, world.embedder)
    world.chat_model.script_knowledge_fit_check(fit_check_picks(world.engine, MUSTS))

    say(
        world,
        EXPECTATIONS,
        stage_plan_answer(
            "Offer a way to see it.",
            lead_move="Explain",
            knowledge=[2],
            knowledge_point=POINT,
        ),
    )

    own, other = knowledge_shown(planner_sees(world)).split(f"\n\n[2] {MUSTS}")
    [item] = rows(
        world,
        "SELECT v.explanation, v.indicators, v.components FROM knowledge_versions v "
        f"WHERE v.id = '{published_version_of(world, 'rejection-sensitivity')}'",
    )
    assert f"More about it: {item['explanation']}" in own
    assert f"Everyday signs:\n- {item['indicators'][0]}" in own
    first_part = item["components"][0]
    assert f"Its parts:\n- {first_part['name']}: {first_part['description']}" in own
    assert (
        f'- {EXAMPLE["move"]}. They say: "{EXAMPLE["user"]}" '
        f'Good: "{EXAMPLE["good"]}" Bad: "{EXAMPLE["bad"]}" Why: {EXAMPLE["why"]}'
    ) in own
    assert (
        f"- {LOOK_ALIKE['question']} (tells it apart from "
        f"{LOOK_ALIKE['tells_apart_from']})"
    ) in own
    assert "Everyday signs:" in other
    assert "Examples" not in other
    assert "Look-alike questions" not in other
    told = reply_told(world)
    assert POINT in told
    assert EXAMPLE["good"] not in told
    assert LOOK_ALIKE["question"] not in told


def test_the_fit_check_reads_they_mean_the_message_and_their_texts_before(
    world: World, tmp_path: Path
) -> None:
    at_explore_together(world, tmp_path)
    say(world, EXPECTATIONS, stage_plan_answer("Ask."))

    say(world, LET_THEM_BE, stage_plan_answer("Ask."))

    shown = fit_check_sees(world)
    assert "What they seem to mean: " in shown
    assert f"Their texts just before, oldest first:\n{EXPECTATIONS}" in shown
    assert f"Their latest message:\n{LET_THEM_BE}" in shown


def test_when_the_fit_check_picks_none_or_fails_only_the_own_item_is_shown(
    world: World, tmp_path: Path
) -> None:
    at_explore_together(world, tmp_path)
    world.chat_model.script_knowledge_fit_check(
        '{"fits": []}', RuntimeError("model down")
    )

    say(world, "the 'i' was just a typo", stage_plan_answer("Carry on."))
    picked_none = knowledge_shown(planner_sees(world))
    say(world, EXPECTATIONS, stage_plan_answer("Carry on."))
    failed = knowledge_shown(planner_sees(world))

    for knowledge in (picked_none, failed):
        assert f"[1] {REJECTION} (construct" in knowledge
        assert "[2]" not in knowledge


def test_from_share_on_the_reply_gets_the_point_and_never_say_lines_only(
    world: World, tmp_path: Path
) -> None:
    at_explore_together(world, tmp_path)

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


def limitation_of(world: World, slug: str) -> str:
    """The first "when it doesn't fit" line of one of the app's published items."""
    [item] = rows(
        world,
        "SELECT v.limitations FROM knowledge_versions v "
        f"WHERE v.id = '{published_version_of(world, slug)}'",
    )
    limitation: str = item["limitations"][0]
    return limitation


def say_with_should_picked(world: World, message: str, plan: str) -> None:
    """Send a message whose Knowledge Fit Check picks "Should" statements.

    The planner then sees the possible reason's own item as [1] and "Should"
    statements as [2].
    """
    world.chat_model.script_knowledge_fit_check(fit_check_picks(world.engine, SHOULD))
    say(world, message, plan)


OTHER = 2


def test_at_explore_a_point_from_another_item_reaches_the_reply(
    world: World, tmp_path: Path
) -> None:
    friends_journey(world, tmp_path)

    say_with_should_picked(
        world,
        HIGH_EXPECTATIONS,
        stage_plan_answer(
            "Offer it back.",
            lead_move="Explain",
            knowledge=[OTHER],
            knowledge_point=POINT,
        ),
    )

    shown = planner_sees(world)
    assert "state Get context" in shown
    assert f"[{OTHER}] {SHOULD} (mechanism" in knowledge_shown(shown)
    told = reply_told(world)
    assert POINT in told
    assert f"- {limitation_of(world, 'should-statements')}" in told
    assert GET_CONTEXT_NOTE in told


@pytest.mark.parametrize("with_another", [False, True])
def test_at_explore_a_point_from_the_possible_reasons_own_item_does_not(
    world: World, tmp_path: Path, with_another: bool
) -> None:
    friends_journey(world, tmp_path)

    say_with_should_picked(
        world,
        HIGH_EXPECTATIONS,
        stage_plan_answer(
            "Ask what happened last time.",
            knowledge=[1, OTHER] if with_another else [1],
            knowledge_point=POINT,
        ),
    )

    assert "state Get context" in planner_sees(world)
    told = reply_told(world)
    assert POINT not in told
    assert "Knowledge passages" not in told
    assert limitation_of(world, "rejection-sensitivity") not in told
    *_, plan = rows(world, "SELECT form FROM stage_plans ORDER BY made_at")
    assert plan["form"]["knowledge_point"] == POINT


@pytest.mark.parametrize(
    ("chosen", "reaches"), [("own", False), ("both", False), ("other", True)]
)
def test_on_the_share_ask_only_a_point_from_another_item_reaches_the_reply(
    world: World, tmp_path: Path, chosen: str, reaches: bool
) -> None:
    friends_journey(world, tmp_path, (NOT_REAL_FRIENDS,))
    knowledge = {"own": [1], "both": [1, OTHER], "other": [OTHER]}[chosen]

    say_with_should_picked(
        world,
        HIGH_EXPECTATIONS,
        stage_plan_answer(
            "Ask whether they want to hear the theory.",
            lead_move="Synthesise",
            knowledge=knowledge,
            knowledge_point=POINT,
        ),
    )

    shown = planner_sees(world)
    assert "step Share" in shown
    assert f"[1] {REJECTION} (construct" in knowledge_shown(shown)
    told = reply_told(world)
    assert (POINT in told) is reaches
    assert ASK_TO_SHARE_NOTE in told


def test_while_hurting_the_point_still_reaches_the_reply(
    world: World, tmp_path: Path
) -> None:
    friends_journey(world, tmp_path)

    world.chat_model.script_understanding(understanding_answer(distress="hurting"))
    say_with_should_picked(
        world,
        f"it hurts honestly. {HIGH_EXPECTATIONS}",
        stage_plan_answer("Offer it back.", knowledge=[OTHER], knowledge_point=POINT),
    )

    assert POINT in reply_told(world)


def test_while_overwhelmed_no_point_reaches_the_reply(
    world: World, tmp_path: Path
) -> None:
    friends_journey(world, tmp_path)
    say_with_should_picked(world, HIGH_EXPECTATIONS, stage_plan_answer("Say it."))
    planner_calls = len(world.chat_model.understand_stage_planner_calls)

    world.chat_model.script_understanding(understanding_answer(distress="overwhelmed"))
    world.clock.advance(timedelta(minutes=1))
    world.chat_model.script("I'm here")
    send_to_webhook(world.client, telegram_text_update("I can't, it's all too much"))

    assert len(world.chat_model.understand_stage_planner_calls) == planner_calls
    assert POINT not in reply_told(world)
