import shutil
from datetime import timedelta
from pathlib import Path
from uuid import UUID

from companion.adapters.postgres.approved_knowledge import load_approved_knowledge
from companion.adapters.postgres.repositories import build_postgres_repositories
from companion.core.journey_rules import reach_step, step_of, understand_journey_for
from companion.core.models import JourneyStepName
from companion.main import APPROVED_KNOWLEDGE_DIR
from tests.fakes import stage_plan_answer
from tests.knowledge_base_helpers import fit_check_picks, published_names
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


def fit_check_sees(world: World) -> str:
    """What the latest Knowledge Fit Check call was given."""
    return world.chat_model.knowledge_fit_check_calls[-1].history[-1].text


def test_the_fit_check_reads_a_card_for_every_published_item(
    world: World, tmp_path: Path
) -> None:
    at_validate(world, tmp_path, ("musts-to-preferences",))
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
    at_validate(world, tmp_path, ("musts-to-preferences",))
    world.chat_model.script_knowledge_fit_check(
        fit_check_picks(world.engine, MUSTS, FRIENDSHIP)
    )

    say(world, EXPECTATIONS, stage_plan_answer("Offer a way to see it."))

    shown = planner_sees(world)
    assert "step Validate" in shown
    knowledge = knowledge_shown(shown)
    assert "up to 3 items of any kind that fit what they are going through" in shown
    assert f"[1] {REJECTION} (construct, knowledge version " in knowledge
    assert f"[2] {MUSTS} (practice, knowledge version " in knowledge
    assert f"[3] {FRIENDSHIP} (concept, knowledge version " in knowledge
    assert "How it works:" in knowledge or "Claims:" in knowledge
    assert MIND_READING not in knowledge
    assert "[4]" not in knowledge


def test_the_fit_check_reads_they_mean_the_message_and_their_texts_before(
    world: World, tmp_path: Path
) -> None:
    at_validate(world, tmp_path)
    say(world, EXPECTATIONS, stage_plan_answer("Ask."))

    say(world, LET_THEM_BE, stage_plan_answer("Ask."))

    shown = fit_check_sees(world)
    assert "What they seem to mean: " in shown
    assert f"Their texts just before, oldest first:\n{EXPECTATIONS}" in shown
    assert f"Their latest message:\n{LET_THEM_BE}" in shown


def test_when_the_fit_check_picks_none_or_fails_only_the_own_item_is_shown(
    world: World, tmp_path: Path
) -> None:
    at_validate(world, tmp_path)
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


def test_the_share_ask_gets_no_point_and_the_fit_check_finds_a_mechanism(
    world: World, tmp_path: Path
) -> None:
    friends_journey(world, tmp_path, (NOT_REAL_FRIENDS,))
    world.chat_model.script_knowledge_fit_check(
        fit_check_picks(world.engine, MIND_READING)
    )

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
    assert f"[2] {MIND_READING} (mechanism" in knowledge
    assert POINT not in reply_told(world)
