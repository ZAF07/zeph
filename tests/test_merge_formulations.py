import json
from datetime import timedelta
from uuid import UUID

from companion.adapters.postgres.repositories import build_postgres_repositories
from companion.core.journey_rules import understand_journey_for
from companion.merge_formulations import MergeDependencies, run
from tests.fakes import FakePhotoViewer
from tests.test_formulation_sharing import publish_pleasing, seed_formulation
from tests.test_journeys import World, rows, world

__all__ = ["world"]

FRIENDS = "saying yes to friends"
GROUP = "going along with the group"
GIRLFRIEND = "going quiet with their girlfriend"


def seed_with_journey(world: World, plain_name: str, supporting: int) -> UUID:
    """Store a Formulation with its Understand Journey, a minute after the last."""
    world.clock.advance(timedelta(minutes=1))
    formulation_id = seed_formulation(
        world.engine,
        world.clock,
        publish_pleasing(world.engine, world.embedder),
        supporting=supporting,
        hypothesis=f"They may be {plain_name}.",
        plain_name=plain_name,
    )
    repositories = build_postgres_repositories(world.engine)
    formulation = next(
        item
        for item in repositories.formulations.list_for_user(
            rows(world, "SELECT id FROM users")[0]["id"]
        )
        if item.id == formulation_id
    )
    journey = understand_journey_for(formulation, world.clock.now())
    assert journey is not None
    repositories.journeys.save(journey)
    return formulation_id


def merge(world: World, *arguments: str, is_production: bool = False) -> list[str]:
    """Run the merge script on the test database, with the friends group scripted."""
    world.chat_model.script(
        json.dumps(
            {
                "groups": [
                    {
                        "formulations": [1, 2],
                        "theme": "saying yes to friends",
                        "scope": "their friend group",
                    }
                ]
            }
        )
    )
    printed: list[str] = []
    exit_code = run(
        list(arguments),
        MergeDependencies(
            repositories=build_postgres_repositories(world.engine),
            chat_model=world.chat_model,
            photo_viewer=FakePhotoViewer(),
            clock=world.clock,
            is_production=is_production,
        ),
        printed.append,
    )
    printed.append(f"exit {exit_code}")
    return printed


def formulation_rows(world: World) -> dict[str, dict[str, object]]:
    """Every Formulation with its evidence count and Journey status, by plain name."""
    return {
        row["plain_name"]: row
        for row in rows(
            world,
            "SELECT f.id, f.plain_name, f.status, f.scope, f.merged_into_id, "
            "(SELECT count(*) FROM formulation_evidence e "
            " WHERE e.formulation_id = f.id) AS evidence, "
            "(SELECT j.status FROM journeys j WHERE j.formulation_id = f.id) "
            " AS journey FROM formulations f",
        )
    }


def test_the_dry_run_lists_groups_and_apply_keeps_the_strongest_and_ends_the_rest(
    world: World,
) -> None:
    friends = seed_with_journey(world, FRIENDS, supporting=3)
    seed_with_journey(world, GROUP, supporting=1)
    seed_with_journey(world, GIRLFRIEND, supporting=2)
    before = formulation_rows(world)

    printed = "\n".join(merge(world, "--all", "--dry-run"))

    shown = world.chat_model.calls[-1].history[0].text
    assert f"[1] {FRIENDS}" in shown
    assert f"[3] {GIRLFRIEND}" in shown
    assert '"I said yes again (0)"' in shown
    assert "Dry run: nothing is changed." in printed
    assert f'Keeps "{FRIENDS}" (hypothesised, 3 supporting' in printed
    assert f'Merges "{GROUP}" (hypothesised, 1 supporting' in printed
    assert f'ends the Understand Journey on "{GROUP}" (active)' in printed
    assert GIRLFRIEND not in printed
    assert printed.endswith("exit 0")
    assert formulation_rows(world) == before

    merge(world, "--all", "--apply")

    after = formulation_rows(world)
    assert after[FRIENDS]["status"] == "hypothesised"
    assert after[FRIENDS]["scope"] == "their friend group"
    assert after[FRIENDS]["evidence"] == 4
    assert after[FRIENDS]["journey"] == "active"
    assert after[GROUP]["status"] == "set_aside"
    assert after[GROUP]["merged_into_id"] == friends
    assert after[GROUP]["journey"] == "ended"
    assert after[GIRLFRIEND] == before[GIRLFRIEND]


def test_a_production_database_is_refused_without_the_owners_flag(
    world: World,
) -> None:
    seed_with_journey(world, FRIENDS, supporting=3)
    seed_with_journey(world, GROUP, supporting=1)
    before = formulation_rows(world)

    printed = merge(world, "--all", "--apply", is_production=True)

    assert printed[-1] == "exit 2"
    assert "Refused: this is a production database." in printed[0]
    assert formulation_rows(world) == before
