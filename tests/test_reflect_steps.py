import json
from datetime import timedelta
from typing import Any
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, insert, text

from companion.adapters.postgres.tables import life_threads
from tests.fakes import (
    FakeAuthVerifier,
    FakeChatChannel,
    FakeClock,
    FakeEmbedder,
    FakeScheduler,
    ScriptedChatModel,
    understanding_answer,
)
from tests.knowledge_base_helpers import add_knowledge, knowledge_version
from tests.telegram_helpers import auth_headers, connect_telegram, owner_headers
from tests.test_curiosity_pace_in_replies import send
from tests.test_formulation_sharing import (
    PLEASING_HYPOTHESIS,
    seed_formulation,
    the_user_id,
)
from tests.test_journeys import (
    World,
    end_now,
    journey_steps,
    rows,
    started,
    the_journey,
)

APPLICABILITY = "When they agree to things they would rather turn down."
MECHANISM = "Saying yes calms the fear of letting someone down, so yes comes first."
FAMILY_ROUTE = "Love that felt earned"
FAMILY_LOOKED_LIKE = "Being easy and helpful was what got warmth from a parent at home."
FAMILY_CLAIM = "Pleasing often grows where warmth at home felt tied to being easy."
SCHOOL_ROUTE = "Teased for standing out"
SCHOOL_LOOKED_LIKE = "Kids at school mocked anyone who spoke up in class."
SCHOOL_CLAIM = "Pleasing can grow from being teased for standing out at school."
LENS_NAME = "Dichotomy of control"
LENS_QUESTION = "Which part of how they react is actually yours to steer?"
LENS_MISREADING = "Stop caring what anyone thinks."
OTHER_HYPOTHESIS = "Maybe checking work again keeps the fear of mistakes quiet."
OTHER_ITEM = "Perfectionism"
OTHER_PATTERN = "Rechecks work"
MEANING_SAID = "it's always at work, and with my mum"
ORIGINS_SAID = "mum only smiled when I was easy to be around"
COSTS_SAID = "it keeps the peace but I end up exhausted"
SEE_NOW = "I keep the peace by giving myself away, and I can choose not to"
EDIT_PUBLISHED = "SET LOCAL session_replication_role = replica"


@pytest.fixture
def world(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    embedder: FakeEmbedder,
    clock: FakeClock,
    scheduler: FakeScheduler,
    seeded_settings: dict[str, Any],
    engine: Engine,
) -> World:
    """A User connected to Telegram, with the app's fakes."""
    connect_telegram(client, auth_verifier, chat_channel)
    return World(
        client,
        auth_verifier,
        chat_model,
        embedder,
        clock,
        scheduler,
        seeded_settings,
        engine,
    )


def item_id_of(world: World, version_id: UUID) -> UUID:
    """The knowledge item a version belongs to."""
    [row] = rows(
        world,
        f"SELECT knowledge_item_id FROM knowledge_versions WHERE id = '{version_id}'",
    )
    item_id: UUID = row["knowledge_item_id"]
    return item_id


def fill_pleasing(world: World) -> UUID:
    """Give the Journey's People-pleasing entry its Reflect fields and claims."""
    [formulation] = rows(world, "SELECT knowledge_version_id FROM formulations")
    version_id: UUID = formulation["knowledge_version_id"]
    origins = [
        {
            "route": SCHOOL_ROUTE,
            "looked_like": SCHOOL_LOOKED_LIKE,
            "fact_check_id": "FC-002",
        },
        {
            "route": FAMILY_ROUTE,
            "looked_like": FAMILY_LOOKED_LIKE,
            "fact_check_id": "FC-001",
        },
    ]
    with world.engine.begin() as connection:
        connection.execute(text(EDIT_PUBLISHED))
        connection.execute(
            text(
                "UPDATE knowledge_versions SET applicability = :applicability, "
                "mechanism = :mechanism, origins = CAST(:origins AS jsonb) "
                "WHERE id = :id"
            ),
            {
                "applicability": [APPLICABILITY],
                "mechanism": MECHANISM,
                "origins": json.dumps(origins),
                "id": version_id,
            },
        )
        for fact_check_id, statement in (
            ("FC-001", FAMILY_CLAIM),
            ("FC-002", SCHOOL_CLAIM),
        ):
            connection.execute(
                text(
                    "INSERT INTO knowledge_claims (knowledge_version_id, type, "
                    "statement, epistemic_status, fact_check_id) VALUES "
                    "(:version, 'finding', :statement, 'emerging', :fact_check_id)"
                ),
                {
                    "version": version_id,
                    "statement": statement,
                    "fact_check_id": fact_check_id,
                },
            )
    return version_id


def add_lens(world: World, linked_to: UUID | None) -> None:
    """Publish the Dichotomy of control concept, linked to an item if given."""
    version_id = add_knowledge(
        world.engine,
        world.embedder,
        knowledge_version(
            LENS_NAME,
            "When they go along with what others ask because keeping others "
            "pleased feels safer: what is theirs to steer?",
            explanation="Saying no can feel less safe than keeping others pleased.",
            type="concept",
        ),
    )
    with world.engine.begin() as connection:
        connection.execute(text(EDIT_PUBLISHED))
        connection.execute(
            text(
                "UPDATE knowledge_versions SET "
                "reflection_questions = CAST(:questions AS jsonb), "
                "misreadings = CAST(:misreadings AS jsonb) WHERE id = :id"
            ),
            {
                "questions": json.dumps(
                    [{"question": LENS_QUESTION, "about": "what is theirs"}]
                ),
                "misreadings": json.dumps(
                    [{"misreading": LENS_MISREADING, "correction": "Care wisely."}]
                ),
                "id": version_id,
            },
        )
        if linked_to is not None:
            connection.execute(
                text(
                    "INSERT INTO knowledge_links (from_item_id, to_item_id, kind) "
                    "VALUES (:from_item, :to_item, 'pairs_with')"
                ),
                {"from_item": item_id_of(world, version_id), "to_item": linked_to},
            )


def add_thread(world: World, title: str, story: str) -> None:
    """Store a Life Thread, embedded with the fake embedder."""
    [embedding] = world.embedder.embed_passages([f"{title}\n{story}"])
    now = world.clock.now()
    with world.engine.begin() as connection:
        connection.execute(
            insert(life_threads).values(
                id=uuid4(),
                user_id=the_user_id(world.engine),
                title=title,
                story=story,
                people=[],
                name_keys=[],
                is_open=False,
                started_at=now,
                updated_at=now,
                embedding=embedding,
            )
        )


def at_step(world: World, step: str, outcomes: dict[str, str] | None = None) -> None:
    """Put the started Journey at a step: every step before it reached."""
    said = outcomes or {}
    order = ["meaning", "origins", "costs_and_gains", "links", "what_i_see_now"]
    with world.engine.begin() as connection:
        for name in order[: order.index(step)]:
            connection.execute(
                text(
                    "UPDATE journey_steps SET status = 'reached', reached_at = :now, "
                    "outcome = :outcome WHERE step = :step"
                ),
                {"now": world.clock.now(), "outcome": said.get(name), "step": name},
            )


def ready(world: World, step: str, **outcomes: str) -> UUID:
    """A Reflect User with a started Journey at a step, with filled knowledge."""
    started(world)
    version_id = fill_pleasing(world)
    at_step(world, step, outcomes)
    return item_id_of(world, version_id)


def take(world: World, message: str = "hello again") -> str:
    """Send a message whose Casual Plan takes the first Journey step."""
    return send(
        world.client,
        world.chat_model,
        world.clock,
        message,
        journey_step={"number": 1, "raised_by_user": False},
    )


def judged(world: World, answer: str, outcome: str | None = None) -> None:
    """End the Conversation, judging the one step taken."""
    end_now(world, {"item": 1, "answer": answer, "time": None, "outcome": outcome})
    world.clock.advance(timedelta(days=1))


ACT_HEADINGS = ("Steps:", "Dose:", "Signs it's working:", "Obstacles:")


def test_meaning_reads_the_items_applicability_and_the_life_map_only(
    world: World,
) -> None:
    ready(world, "meaning")

    shown = take(world)

    assert "step Meaning" in shown
    assert f"When it fits: {APPLICABILITY}" in shown
    assert "How it works:" not in shown
    assert "Origins:" not in shown
    assert FAMILY_CLAIM not in shown
    assert not any(heading in shown for heading in ACT_HEADINGS)


def test_origins_offers_the_one_route_closest_to_their_life_threads_and_its_claim(
    world: World,
) -> None:
    ready(world, "origins", meaning=MEANING_SAID)
    add_thread(
        world,
        "Love that felt earned at home",
        "Being easy and helpful got warmth from a parent at home.",
    )

    shown = take(world)

    assert "step Origins" in shown
    assert f"- {FAMILY_ROUTE}: {FAMILY_LOOKED_LIKE}" in shown
    assert FAMILY_CLAIM in shown
    assert SCHOOL_ROUTE not in shown
    assert SCHOOL_CLAIM not in shown
    assert "Love that felt earned at home" in shown
    assert "High sensitivity" in shown
    assert "When it fits:" not in shown
    assert not any(heading in shown for heading in ACT_HEADINGS)
    assert FAMILY_ROUTE in world.chat_model.calls[-1].instructions


def test_origins_with_no_close_life_thread_offers_no_route_and_asks_openly(
    world: World,
) -> None:
    ready(world, "origins", meaning=MEANING_SAID)
    add_thread(world, "Bike repairs", "Fixing the gears on a racing bicycle.")

    shown = take(world)

    assert "step Origins" in shown
    assert "ask openly" in shown
    assert FAMILY_ROUTE not in shown
    assert SCHOOL_ROUTE not in shown
    assert FAMILY_CLAIM not in shown


def test_the_origins_answer_is_kept_in_their_words(world: World) -> None:
    ready(world, "origins", meaning=MEANING_SAID)
    take(world)
    send(world.client, world.chat_model, world.clock, f"honestly, {ORIGINS_SAID}")

    judged(world, "reached", ORIGINS_SAID)

    origins = journey_steps(world)["origins"]
    assert (origins["status"], origins["outcome"]) == ("reached", ORIGINS_SAID)


@pytest.mark.parametrize("answer", ["avoided", "brushed_off"])
def test_origins_is_skipped_when_they_avoid_it_and_costs_and_gains_comes_next(
    world: World, answer: str
) -> None:
    ready(world, "origins", meaning=MEANING_SAID)
    take(world)
    send(world.client, world.chat_model, world.clock, "eh, anyway, how was your day")

    judged(world, answer)

    assert journey_steps(world)["origins"]["status"] == "skipped"
    assert the_journey(world)["brush_offs"] == 0
    assert "step Costs and gains" in take(world)


def test_origins_is_never_offered_while_they_are_struggling(world: World) -> None:
    ready(world, "origins", meaning=MEANING_SAID)
    world.chat_model.script_understanding(understanding_answer(struggling=True))

    shown = take(world)

    assert "Journey next steps" not in shown
    assert journey_steps(world)["origins"]["status"] == "pending"


def test_costs_and_gains_reads_the_mechanism_and_what_happened_when_they_did_it(
    world: World,
) -> None:
    ready(world, "costs_and_gains", meaning=MEANING_SAID)

    shown = take(world)

    assert "step Costs and gains" in shown
    assert f"How it works: {MECHANISM}" in shown
    assert "I said yes again (0)" in shown
    assert "When it fits:" not in shown
    assert FAMILY_ROUTE not in shown


def add_other_formulation(world: World) -> None:
    """Store another Formulation the User recognised, on Perfectionism."""
    version_id = add_knowledge(
        world.engine,
        world.embedder,
        knowledge_version(OTHER_ITEM, "Holding yourself to standards no one can meet."),
    )
    other_id = seed_formulation(
        world.engine,
        world.clock,
        version_id,
        status="supported_and_relevant",
        hypothesis=OTHER_HYPOTHESIS,
        recognised_at=world.clock.now() - timedelta(days=2),
    )
    with world.engine.begin() as connection:
        connection.execute(
            text(
                "UPDATE patterns SET name = :name WHERE id = "
                "(SELECT pattern_id FROM formulations WHERE id = :id)"
            ),
            {"name": OTHER_PATTERN, "id": other_id},
        )


def test_links_reads_their_other_recognised_formulations_and_patterns(
    world: World,
) -> None:
    ready(world, "links", meaning=MEANING_SAID)
    add_other_formulation(world)

    shown = take(world)

    assert "step Links" in shown
    assert OTHER_HYPOTHESIS in shown
    assert f"{OTHER_ITEM} (mechanism" in shown
    assert OTHER_PATTERN in shown
    assert f"How it works: {MECHANISM}" not in shown


def test_links_is_skipped_when_they_recognised_no_other_formulation(
    world: World,
) -> None:
    ready(world, "links", meaning=MEANING_SAID)

    shown = take(world)

    assert "step What I see now" in shown
    assert journey_steps(world)["links"]["status"] == "skipped"


def test_a_linked_concept_is_offered_as_the_lens_at_any_step(world: World) -> None:
    item_id = ready(world, "meaning")
    add_lens(world, linked_to=item_id)

    shown = take(world)

    assert "A way of seeing it that may fit" in shown
    assert f"{LENS_NAME} (concept" in shown
    assert LENS_QUESTION in shown
    assert LENS_MISREADING in shown


def test_with_no_linked_concept_one_found_by_meaning_is_the_lens(world: World) -> None:
    ready(world, "meaning")
    add_lens(world, linked_to=None)

    shown = take(world)

    assert f"{LENS_NAME} (concept" in shown
    assert LENS_QUESTION in shown


def test_with_no_concept_close_enough_there_is_no_lens(world: World) -> None:
    ready(world, "meaning")

    shown = take(world)

    assert "A way of seeing it that may fit" not in shown


def test_what_i_see_now_reads_the_lens_and_the_earlier_steps_outcomes(
    world: World,
) -> None:
    item_id = ready(
        world,
        "what_i_see_now",
        meaning=MEANING_SAID,
        origins=ORIGINS_SAID,
        costs_and_gains=COSTS_SAID,
    )
    add_lens(world, linked_to=item_id)

    shown = take(world)

    assert "step What I see now" in shown
    for said in (MEANING_SAID, ORIGINS_SAID, COSTS_SAID):
        assert f'"{said}"' in shown
    assert LENS_QUESTION in shown
    assert f"When it fits: {APPLICABILITY}" not in shown
    assert f"How it works: {MECHANISM}" not in shown


def test_reaching_what_i_see_now_keeps_a_reflection_in_their_words_and_ends_it(
    world: World,
) -> None:
    ready(world, "what_i_see_now", meaning=MEANING_SAID)
    take(world)
    send(world.client, world.chat_model, world.clock, f"I think {SEE_NOW}, really")

    judged(world, "reached", SEE_NOW)

    journey = the_journey(world)
    assert journey["status"] == "ended"
    [reflection] = rows(world, "SELECT * FROM reflections")
    assert reflection["text"] == SEE_NOW
    assert reflection["journey_id"] == journey["id"]
    assert journey_steps(world)["what_i_see_now"]["outcome"] == SEE_NOW
    assert "Journey next steps" not in take(world)


def test_what_i_see_now_not_in_their_words_is_not_reached_and_keeps_nothing(
    world: World,
) -> None:
    ready(world, "what_i_see_now", meaning=MEANING_SAID)
    take(world)
    send(world.client, world.chat_model, world.clock, "yeah true")

    judged(world, "reached", "They see they give themselves away.")

    assert rows(world, "SELECT * FROM reflections") == []
    assert journey_steps(world)["what_i_see_now"]["status"] == "in_progress"
    assert the_journey(world)["status"] == "active"


def test_a_reflection_stays_when_its_journey_is_deleted(world: World) -> None:
    ready(world, "what_i_see_now", meaning=MEANING_SAID)
    take(world)
    send(world.client, world.chat_model, world.clock, f"I think {SEE_NOW}, really")
    judged(world, "reached", SEE_NOW)

    with world.engine.begin() as connection:
        connection.execute(text("DELETE FROM journeys"))

    [reflection] = rows(world, "SELECT * FROM reflections")
    assert (reflection["text"], reflection["journey_id"]) == (SEE_NOW, None)


def reflected(world: World) -> None:
    """Take a Reflect User through "What I see now" to a kept Reflection."""
    ready(world, "what_i_see_now", meaning=MEANING_SAID)
    take(world)
    send(world.client, world.chat_model, world.clock, f"I think {SEE_NOW}, really")
    judged(world, "reached", SEE_NOW)


def home(world: World) -> dict[str, Any]:
    """Read the User's Dashboard home."""
    response = world.client.get(
        "/api/home", headers=auth_headers(world.auth_verifier, "user_maya")
    )
    assert response.status_code == 200, response.text
    body: dict[str, Any] = response.json()
    return body


def test_home_shows_active_journeys_with_their_next_step_and_recognised_ones(
    world: World,
) -> None:
    ready(world, "costs_and_gains", meaning=MEANING_SAID)

    shown = home(world)

    assert shown["journeys"] == [
        {
            "id": str(the_journey(world)["id"]),
            "stage": "reflect",
            "next_step": "costs_and_gains",
            "hypothesis": PLEASING_HYPOTHESIS,
        }
    ]
    [recognised] = shown["recognised"]
    assert recognised["hypothesis"] == PLEASING_HYPOTHESIS
    assert shown["reflections"] == []


def test_home_shows_reflections_and_a_user_can_delete_one(world: World) -> None:
    reflected(world)
    headers = auth_headers(world.auth_verifier, "user_maya")

    [reflection] = home(world)["reflections"]
    assert reflection["text"] == SEE_NOW
    assert home(world)["journeys"] == []
    response = world.client.delete(
        f"/api/reflections/{reflection['id']}", headers=headers
    )

    assert response.status_code == 204
    assert home(world)["reflections"] == []
    again = world.client.delete(f"/api/reflections/{reflection['id']}", headers=headers)
    assert again.status_code == 404


def test_a_user_cannot_delete_another_users_reflection(world: World) -> None:
    reflected(world)
    [reflection] = home(world)["reflections"]
    other = auth_headers(world.auth_verifier, "user_ren")
    world.client.get("/api/me", headers=other)

    response = world.client.delete(
        f"/api/reflections/{reflection['id']}", headers=other
    )

    assert response.status_code == 404
    assert len(rows(world, "SELECT * FROM reflections")) == 1


def test_admins_see_only_a_count_of_reflections(world: World) -> None:
    reflected(world)

    response = world.client.get(
        "/api/admin/users", headers=owner_headers(world.client, world.auth_verifier)
    )

    assert response.status_code == 200, response.text
    [maya] = [
        row
        for row in response.json()["users"]
        if row["email"] == "user_maya@example.com"
    ]
    assert maya["reflection_count"] == 1
    assert SEE_NOW not in response.text
