import json
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, text
from sqlalchemy.exc import IntegrityError

from companion.adapters.postgres.knowledge_base_seed import VersionStatus
from companion.adapters.postgres.repositories import build_postgres_repositories
from companion.core.models import FormulationChanges
from tests.fakes import (
    FakeAuthVerifier,
    FakeChatChannel,
    FakeClock,
    FakeEmbedder,
    FakeScheduler,
    ScriptedChatModel,
    ToolCall,
)
from tests.knowledge_base_helpers import add_knowledge, knowledge_version
from tests.telegram_helpers import (
    OWNER_TELEGRAM_USER_ID,
    auth_headers,
    connect_owner_telegram,
    connect_telegram,
    owner_headers,
    send_to_webhook,
    telegram_text_update,
)
from tests.test_model_call_log import list_traces, open_trace
from tests.test_observations_and_patterns import (
    DEADLINE_STORY,
    SISTER_STORY,
    SMALL_TALK,
    end_conversation,
    observation_answer,
    observed,
    pattern_answer,
    says_yes_pattern,
)
from tests.test_older_summaries import set_settings
from tests.test_post_conversation import processing_answer, quiet_gap

FRIEND_STORY = "My friend asked for a lift to the airport at 5am and I agreed again"
BOSS_STORY = "My boss asked me to cover the weekend and I told him no this time"
KEEP_PUBLISHED = "knowledge_versions_published_are_kept"
PLEASING_HYPOTHESIS = (
    "They may go along with what others ask because keeping others pleased "
    "feels safer than saying no."
)
AVOIDANCE_HYPOTHESIS = (
    "They may say yes to get away from the discomfort of a refusal in the moment."
)


def pleasing_version(
    indicators: tuple[str, ...] = ("goes along with it and says nothing",),
) -> dict[str, Any]:
    """People-pleasing's knowledge version, with the indicators given."""
    return knowledge_version(
        "People-pleasing",
        "Putting what someone asks ahead of your own needs to keep them pleased.",
        mechanism="Saying nothing avoids the risk of someone being displeased.",
        indicators=indicators,
    )


def publish_pleasing_and_avoidance(
    engine: Engine, embedder: FakeEmbedder
) -> tuple[UUID, UUID]:
    """Publish the two knowledge entries that fit going along and saying nothing."""
    pleasing = add_knowledge(engine, embedder, pleasing_version())
    avoidance = add_knowledge(
        engine,
        embedder,
        knowledge_version(
            "Experiential avoidance",
            "Acting to get away from an uncomfortable feeling when someone asks.",
        ),
    )
    return pleasing, avoidance


def formulation_answer(
    formulation: dict[str, Any] | None,
    *competing: dict[str, Any],
    adds_to: int | None = None,
) -> str:
    """Build the JSON the Formulation model answers with."""
    return json.dumps(
        {
            "formulation": formulation,
            "competing": list(competing),
            **({"adds_to": adds_to} if adds_to is not None else {}),
        }
    )


def proposed(
    knowledge: int | None = 1,
    evidence: dict[int, str] | None = None,
    hypothesis: str = PLEASING_HYPOTHESIS,
    plain_name: str | None = None,
    scope: str | None = None,
) -> dict[str, Any]:
    """Build a Formulation as the model writes it."""
    return {
        "knowledge": knowledge,
        "hypothesis": hypothesis,
        **({"plain_name": plain_name} if plain_name is not None else {}),
        **({"scope": scope} if scope is not None else {}),
        "reasoning": "Both times someone asked for more and they kept quiet.",
        "evidence": [
            {"observation": number, "stance": stance, "reasoning": "Their words."}
            for number, stance in (evidence or {1: "supports", 2: "supports"}).items()
        ],
        "missing_evidence": ["What they fear would happen if they said no"],
        "exploration_questions": ["What goes through your mind just before?"],
    }


def stored_formulations(engine: Engine) -> list[dict[str, Any]]:
    """Every stored Formulation with its knowledge item's name, oldest first."""
    with engine.connect() as connection:
        rows = connection.execute(
            text(
                "SELECT f.id, f.hypothesis, f.reasoning, f.status, f.scope, "
                "f.plain_name, f.missing_evidence, f.exploration_questions, "
                "f.knowledge_version_id, p.name AS pattern_name, "
                "i.name AS knowledge_name, v.status::text AS version_status "
                "FROM formulations f "
                "JOIN patterns p ON p.id = f.pattern_id "
                "JOIN knowledge_versions v ON v.id = f.knowledge_version_id "
                "JOIN knowledge_items i ON i.id = v.knowledge_item_id "
                "ORDER BY f.created_at, f.hypothesis"
            )
        ).mappings()
        return [dict(row) for row in rows]


def stored_formulation_evidence(engine: Engine) -> list[tuple[str, str, str]]:
    """Every Formulation evidence link: the hypothesis, the quote and the stance."""
    with engine.connect() as connection:
        rows = connection.execute(
            text(
                "SELECT f.hypothesis, o.source_excerpt, e.stance "
                "FROM formulation_evidence e "
                "JOIN formulations f ON f.id = e.formulation_id "
                "JOIN observations o ON o.id = e.observation_id "
                "ORDER BY f.created_at, o.occurred_at"
            )
        ).all()
        return [(row.hypothesis, row.source_excerpt, row.stance) for row in rows]


def have_two_conversations(
    client: TestClient,
    chat_model: ScriptedChatModel,
    clock: FakeClock,
    scheduler: FakeScheduler,
    seeded_settings: dict[str, Any],
    formulations: str | Exception | ToolCall | None = None,
) -> None:
    """End two Conversations about going along; the second starts the Pattern."""
    end_conversation(
        client,
        chat_model,
        clock,
        scheduler,
        seeded_settings,
        DEADLINE_STORY,
        observation_answer(observed("I stayed late and said nothing")),
    )
    clock.advance(timedelta(days=2))
    if formulations is not None:
        chat_model.script_formulations(formulations)
    end_conversation(
        client,
        chat_model,
        clock,
        scheduler,
        seeded_settings,
        SISTER_STORY,
        observation_answer(observed("I said yes like always")),
        pattern_answer(new_patterns=[says_yes_pattern(1, 2)]),
    )


def have_another_conversation(
    client: TestClient,
    chat_model: ScriptedChatModel,
    clock: FakeClock,
    scheduler: FakeScheduler,
    seeded_settings: dict[str, Any],
    said: str,
    quote: str,
    stance: str = "supports",
    formulations: str | None = None,
) -> None:
    """End a later Conversation whose one Observation is linked to the Pattern."""
    clock.advance(timedelta(days=2))
    if formulations is not None:
        chat_model.script_formulations(formulations)
    end_conversation(
        client,
        chat_model,
        clock,
        scheduler,
        seeded_settings,
        said,
        observation_answer(observed(quote)),
        pattern_answer(
            links=[
                {
                    "observation": 1,
                    "pattern": 1,
                    "stance": stance,
                    "reasoning": "Asked for more again.",
                }
            ]
        ),
    )


def test_a_conversation_end_writes_a_hypothesised_formulation_grounded_in_knowledge(
    client: TestClient,
    engine: Engine,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    embedder: FakeEmbedder,
    clock: FakeClock,
    scheduler: FakeScheduler,
    seeded_settings: dict[str, Any],
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)
    pleasing, _ = publish_pleasing_and_avoidance(engine, embedder)

    have_two_conversations(
        client,
        chat_model,
        clock,
        scheduler,
        seeded_settings,
        formulation_answer(
            proposed(
                knowledge=1,
                evidence={1: "supports", 2: "unclear"},
                scope="at work and with their sister",
            )
        ),
    )

    [formulation] = stored_formulations(engine)
    assert formulation["status"] == "hypothesised"
    assert formulation["scope"] == "at work and with their sister"
    assert formulation["hypothesis"] == PLEASING_HYPOTHESIS
    assert formulation["pattern_name"] == "Goes along, says nothing"
    assert formulation["knowledge_version_id"] == pleasing
    assert formulation["version_status"] == "published"
    assert formulation["missing_evidence"] == [
        "What they fear would happen if they said no"
    ]
    assert formulation["exploration_questions"] == [
        "What goes through your mind just before?"
    ]
    assert stored_formulation_evidence(engine) == [
        (PLEASING_HYPOTHESIS, "I stayed late and said nothing", "supports"),
        (PLEASING_HYPOTHESIS, "I said yes like always", "unclear"),
    ]


def stored_understand_journeys(engine: Engine) -> list[dict[str, Any]]:
    """Every Understand Journey with its Formulation's plain name and steps."""
    with engine.connect() as connection:
        rows = connection.execute(
            text(
                "SELECT j.id, j.status, f.plain_name, f.hypothesis, "
                "array_agg(s.step || ':' || s.status ORDER BY s.position) AS steps "
                "FROM journeys j JOIN formulations f ON f.id = j.formulation_id "
                "JOIN journey_steps s ON s.journey_id = j.id "
                "WHERE j.stage = 'understand' "
                "GROUP BY j.id, f.plain_name, f.hypothesis, f.created_at "
                "ORDER BY f.created_at"
            )
        ).mappings()
        return [dict(row) for row in rows]


def test_a_new_formulation_has_an_understand_journey_at_explore_with_a_plain_name(
    client: TestClient,
    engine: Engine,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    embedder: FakeEmbedder,
    clock: FakeClock,
    scheduler: FakeScheduler,
    seeded_settings: dict[str, Any],
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)
    publish_pleasing_and_avoidance(engine, embedder)

    have_two_conversations(
        client,
        chat_model,
        clock,
        scheduler,
        seeded_settings,
        formulation_answer(proposed(plain_name="Going along to keep the peace")),
    )

    [journey] = stored_understand_journeys(engine)
    assert journey["plain_name"] == "Going along to keep the peace"
    assert journey["status"] == "active"
    assert journey["steps"] == [
        "get_context:pending",
        "share:pending",
        "explore_together:pending",
        "aware:pending",
    ]


def test_a_formulation_with_no_plain_name_gets_one_from_its_hypothesis(
    client: TestClient,
    engine: Engine,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    embedder: FakeEmbedder,
    clock: FakeClock,
    scheduler: FakeScheduler,
    seeded_settings: dict[str, Any],
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)
    publish_pleasing_and_avoidance(engine, embedder)

    have_two_conversations(
        client,
        chat_model,
        clock,
        scheduler,
        seeded_settings,
        formulation_answer(proposed()),
    )

    [journey] = stored_understand_journeys(engine)
    assert journey["plain_name"] == "go along with what others ask"


def test_the_formulation_call_is_shown_the_pattern_its_evidence_and_knowledge(
    client: TestClient,
    engine: Engine,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    embedder: FakeEmbedder,
    clock: FakeClock,
    scheduler: FakeScheduler,
    seeded_settings: dict[str, Any],
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)
    publish_pleasing_and_avoidance(engine, embedder)
    add_knowledge(
        engine,
        embedder,
        knowledge_version("Draft idea", "Going along and saying nothing, in draft."),
        VersionStatus.DRAFT,
    )

    have_two_conversations(client, chat_model, clock, scheduler, seeded_settings)

    [call] = chat_model.formulation_calls
    shown = call.history[0].text
    assert call.thinking is True
    assert [tool.name for tool in call.tools] == ["past_day"]
    assert "Goes along, says nothing (emerging)" in shown
    assert "[1] 11 Nov 2026 (supports the Pattern): (behaviour)" in shown
    assert 'Their words: "I stayed late and said nothing"' in shown
    assert 'Their words: "I said yes like always"' in shown
    assert "This Pattern has no Formulation yet." in shown
    assert "[1] People-pleasing (mechanism, knowledge version" in shown
    assert "Experiential avoidance (mechanism, knowledge version" in shown
    assert "Draft idea" not in shown
    assert "Talked about their day." in shown
    assert stored_formulations(engine) == []


def test_the_formulation_step_runs_after_patterns_and_before_curiosities(
    client: TestClient,
    engine: Engine,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    embedder: FakeEmbedder,
    clock: FakeClock,
    scheduler: FakeScheduler,
    seeded_settings: dict[str, Any],
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)
    publish_pleasing_and_avoidance(engine, embedder)

    have_two_conversations(client, chat_model, clock, scheduler, seeded_settings)

    end_steps = [
        step
        for step in chat_model.call_order
        if step in {"observations", "patterns", "formulations", "curiosity_keeping"}
    ]
    assert end_steps[-4:] == [
        "observations",
        "patterns",
        "formulations",
        "curiosity_keeping",
    ]


def test_a_conversation_with_no_new_observations_makes_no_formulation_call(
    client: TestClient,
    engine: Engine,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    embedder: FakeEmbedder,
    clock: FakeClock,
    scheduler: FakeScheduler,
    seeded_settings: dict[str, Any],
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)
    publish_pleasing_and_avoidance(engine, embedder)
    set_settings(client, auth_verifier, {"formulation_calls_per_conversation_end": 0})
    have_two_conversations(client, chat_model, clock, scheduler, seeded_settings)
    set_settings(client, auth_verifier, {"formulation_calls_per_conversation_end": 3})
    clock.advance(timedelta(days=1))

    end_conversation(
        client,
        chat_model,
        clock,
        scheduler,
        seeded_settings,
        SMALL_TALK,
        observation_answer(),
    )

    assert chat_model.formulation_calls == []


def test_a_link_to_a_knowledge_entry_that_was_not_shown_is_refused(
    client: TestClient,
    engine: Engine,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    embedder: FakeEmbedder,
    clock: FakeClock,
    scheduler: FakeScheduler,
    seeded_settings: dict[str, Any],
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)
    publish_pleasing_and_avoidance(engine, embedder)

    have_two_conversations(
        client,
        chat_model,
        clock,
        scheduler,
        seeded_settings,
        formulation_answer(proposed(knowledge=3)),
    )

    assert len(chat_model.formulation_calls) == 1
    assert stored_formulations(engine) == []
    assert stored_formulation_evidence(engine) == []


def test_none_fits_creates_nothing_and_the_pattern_waits_for_new_observations(
    client: TestClient,
    engine: Engine,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    embedder: FakeEmbedder,
    clock: FakeClock,
    scheduler: FakeScheduler,
    seeded_settings: dict[str, Any],
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)
    publish_pleasing_and_avoidance(engine, embedder)
    clock.advance(timedelta(days=60))
    have_two_conversations(
        client,
        chat_model,
        clock,
        scheduler,
        seeded_settings,
        formulation_answer(None),
    )
    assert stored_formulations(engine) == []

    clock.advance(timedelta(days=1))
    end_conversation(
        client,
        chat_model,
        clock,
        scheduler,
        seeded_settings,
        "I think I want to learn to bake bread this winter",
        observation_answer(
            observed("I want to learn to bake bread", type="intention", situation=None)
        ),
        pattern_answer(),
    )
    assert len(chat_model.formulation_calls) == 1

    have_another_conversation(
        client,
        chat_model,
        clock,
        scheduler,
        seeded_settings,
        FRIEND_STORY,
        "I agreed again",
        formulations=formulation_answer(
            proposed(knowledge=1, evidence={3: "supports"})
        ),
    )

    assert len(chat_model.formulation_calls) == 2
    assert [item["hypothesis"] for item in stored_formulations(engine)] == [
        PLEASING_HYPOTHESIS
    ]


def publish_live_now(
    engine: Engine,
    embedder: FakeEmbedder,
    clock: FakeClock,
    version: dict[str, Any],
) -> UUID:
    """Publish a knowledge version that goes live at the clock's time."""
    version_id = add_knowledge(engine, embedder, version)
    with engine.begin() as connection:
        connection.execute(
            text(f"ALTER TABLE knowledge_versions DISABLE TRIGGER {KEEP_PUBLISHED}")
        )
        connection.execute(
            text("UPDATE knowledge_versions SET published_at = :at WHERE id = :id"),
            {"at": clock.now(), "id": version_id},
        )
        connection.execute(
            text(f"ALTER TABLE knowledge_versions ENABLE TRIGGER {KEEP_PUBLISHED}")
        )
    return version_id


def formulation_checked_at(engine: Engine) -> list[Any]:
    """When each Pattern was last looked at for a first Formulation."""
    with engine.connect() as connection:
        return list(
            connection.execute(
                text("SELECT formulation_checked_at FROM patterns ORDER BY created_at")
            ).scalars()
        )


def end_unlinked_conversation(
    client: TestClient,
    chat_model: ScriptedChatModel,
    clock: FakeClock,
    scheduler: FakeScheduler,
    seeded_settings: dict[str, Any],
) -> None:
    """End a Conversation whose one Observation joins no Pattern."""
    clock.advance(timedelta(days=1))
    end_conversation(
        client,
        chat_model,
        clock,
        scheduler,
        seeded_settings,
        "I think I want to learn to bake bread this winter",
        observation_answer(
            observed("I want to learn to bake bread", type="intention", situation=None)
        ),
        pattern_answer(),
    )


@pytest.mark.parametrize(
    ("name", "definition"),
    [
        ("Rumination", "Going over what someone asked again and again after yes."),
        ("People-pleasing", "Saying yes to keep someone pleased, a newer wording."),
    ],
)
def test_a_pattern_nothing_fitted_is_asked_again_when_new_knowledge_would_be_shown(
    name: str,
    definition: str,
    client: TestClient,
    engine: Engine,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    embedder: FakeEmbedder,
    clock: FakeClock,
    scheduler: FakeScheduler,
    seeded_settings: dict[str, Any],
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)
    publish_pleasing_and_avoidance(engine, embedder)
    clock.advance(timedelta(days=60))
    have_two_conversations(
        client, chat_model, clock, scheduler, seeded_settings, formulation_answer(None)
    )
    clock.advance(timedelta(hours=5))
    version_id = publish_live_now(
        engine, embedder, clock, knowledge_version(name, definition)
    )

    chat_model.script_formulations(formulation_answer(None))
    end_unlinked_conversation(client, chat_model, clock, scheduler, seeded_settings)

    assert len(chat_model.formulation_calls) == 2
    assert f"knowledge version {version_id}" in (
        chat_model.formulation_calls[1].history[0].text
    )


@pytest.mark.parametrize(
    ("version", "calls"),
    [
        (
            {
                **pleasing_version(),
                "examples": [
                    {
                        "move": "Reflect",
                        "user": "I just said yes again.",
                        "good": "Yes came out before you'd checked with yourself?",
                        "bad": "You're a people-pleaser.",
                        "why": "It stays with their moment, no label.",
                    }
                ],
                "look_alike_questions": [
                    {
                        "question": "Do they say yes to keep someone pleased?",
                        "tells_apart_from": "Experiential avoidance",
                    }
                ],
            },
            1,
        ),
        (pleasing_version(("goes along with it", "agrees, then regrets it")), 2),
    ],
)
def test_a_new_version_rechecks_patterns_only_when_its_fit_changed(
    version: dict[str, Any],
    calls: int,
    client: TestClient,
    engine: Engine,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    embedder: FakeEmbedder,
    clock: FakeClock,
    scheduler: FakeScheduler,
    seeded_settings: dict[str, Any],
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)
    publish_pleasing_and_avoidance(engine, embedder)
    clock.advance(timedelta(days=60))
    have_two_conversations(
        client, chat_model, clock, scheduler, seeded_settings, formulation_answer(None)
    )
    clock.advance(timedelta(hours=5))
    publish_live_now(engine, embedder, clock, version)

    chat_model.script_formulations(formulation_answer(None))
    end_unlinked_conversation(client, chat_model, clock, scheduler, seeded_settings)

    assert len(chat_model.formulation_calls) == calls


def test_a_pattern_is_marked_checked_with_no_call_when_new_knowledge_wouldnt_be_shown(
    client: TestClient,
    engine: Engine,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    embedder: FakeEmbedder,
    clock: FakeClock,
    scheduler: FakeScheduler,
    seeded_settings: dict[str, Any],
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)
    publish_pleasing_and_avoidance(engine, embedder)
    clock.advance(timedelta(days=60))
    have_two_conversations(
        client, chat_model, clock, scheduler, seeded_settings, formulation_answer(None)
    )
    [first_check] = formulation_checked_at(engine)
    clock.advance(timedelta(hours=5))
    publish_live_now(
        engine,
        embedder,
        clock,
        knowledge_version(
            "Saying no kindly",
            "A practice for turning down what someone asks.",
            type="practice",
        ),
    )

    end_unlinked_conversation(client, chat_model, clock, scheduler, seeded_settings)

    assert len(chat_model.formulation_calls) == 1
    [second_check] = formulation_checked_at(engine)
    assert second_check > first_check
    end_unlinked_conversation(client, chat_model, clock, scheduler, seeded_settings)
    assert len(chat_model.formulation_calls) == 1
    assert formulation_checked_at(engine) == [second_check]


def test_an_unreadable_answer_is_asked_again_once_and_then_changes_nothing(
    client: TestClient,
    engine: Engine,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    embedder: FakeEmbedder,
    clock: FakeClock,
    scheduler: FakeScheduler,
    seeded_settings: dict[str, Any],
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)
    publish_pleasing_and_avoidance(engine, embedder)
    chat_model.script_formulations("no idea")

    have_two_conversations(
        client, chat_model, clock, scheduler, seeded_settings, "still no idea"
    )

    assert len(chat_model.formulation_calls) == 2
    assert stored_formulations(engine) == []
    assert pattern_checked_at(engine, "Goes along, says nothing") is None


def test_the_model_can_read_a_past_day_before_it_answers(
    client: TestClient,
    engine: Engine,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    embedder: FakeEmbedder,
    clock: FakeClock,
    scheduler: FakeScheduler,
    seeded_settings: dict[str, Any],
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)
    publish_pleasing_and_avoidance(engine, embedder)
    chat_model.script_formulations(ToolCall("past_day", {"date": "2026-11-11"}))

    have_two_conversations(
        client,
        chat_model,
        clock,
        scheduler,
        seeded_settings,
        formulation_answer(proposed()),
    )

    [call] = chat_model.formulation_calls
    [past_day] = call.tool_results
    assert DEADLINE_STORY in past_day
    assert len(stored_formulations(engine)) == 1


def test_new_evidence_updates_the_formulation_in_one_call(
    client: TestClient,
    engine: Engine,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    embedder: FakeEmbedder,
    clock: FakeClock,
    scheduler: FakeScheduler,
    seeded_settings: dict[str, Any],
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)
    _, avoidance = publish_pleasing_and_avoidance(engine, embedder)
    have_two_conversations(
        client,
        chat_model,
        clock,
        scheduler,
        seeded_settings,
        formulation_answer(proposed()),
    )
    [before] = stored_formulations(engine)

    have_another_conversation(
        client,
        chat_model,
        clock,
        scheduler,
        seeded_settings,
        FRIEND_STORY,
        "I agreed again",
        formulations=formulation_answer(
            proposed(
                knowledge=2, evidence={3: "supports"}, hypothesis=AVOIDANCE_HYPOTHESIS
            )
        ),
    )

    update_call = chat_model.formulation_calls[-1]
    shown = update_call.history[0].text
    assert len(chat_model.formulation_calls) == 2
    assert "The Formulation to update:" in shown
    assert "Status: hypothesised, not shared yet." in shown
    assert "Linked knowledge entry: [1]." in shown
    assert f"Hypothesis: {PLEASING_HYPOTHESIS}" in shown
    assert "assessed before: supports the Formulation" in shown
    assert "[3] 15 Nov 2026 (supports the Pattern; new, not assessed yet)" in shown
    [after] = stored_formulations(engine)
    assert after["id"] == before["id"]
    assert after["hypothesis"] == AVOIDANCE_HYPOTHESIS
    assert after["knowledge_version_id"] == avoidance
    assert stored_formulation_evidence(engine) == [
        (AVOIDANCE_HYPOTHESIS, "I stayed late and said nothing", "supports"),
        (AVOIDANCE_HYPOTHESIS, "I said yes like always", "supports"),
        (AVOIDANCE_HYPOTHESIS, "I agreed again", "supports"),
    ]


def test_a_strong_competing_explanation_becomes_its_own_formulation(
    client: TestClient,
    engine: Engine,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    embedder: FakeEmbedder,
    clock: FakeClock,
    scheduler: FakeScheduler,
    seeded_settings: dict[str, Any],
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)
    pleasing, avoidance = publish_pleasing_and_avoidance(engine, embedder)

    have_two_conversations(
        client,
        chat_model,
        clock,
        scheduler,
        seeded_settings,
        formulation_answer(
            proposed(knowledge=1),
            proposed(knowledge=2, hypothesis=AVOIDANCE_HYPOTHESIS),
            proposed(knowledge=9, hypothesis="Something made up."),
        ),
    )

    assert {
        (item["hypothesis"], item["knowledge_version_id"], item["status"])
        for item in stored_formulations(engine)
    } == {
        (PLEASING_HYPOTHESIS, pleasing, "hypothesised"),
        (AVOIDANCE_HYPOTHESIS, avoidance, "hypothesised"),
    }

    have_another_conversation(
        client,
        chat_model,
        clock,
        scheduler,
        seeded_settings,
        FRIEND_STORY,
        "I agreed again",
    )
    newest_calls = chat_model.formulation_calls[-2:]
    assert len(chat_model.formulation_calls) == 3
    for call in newest_calls:
        assert "Other Formulations of this Pattern:\n- (hypothesised" in (
            call.history[0].text
        )


def test_contradicting_evidence_sets_a_formulation_aside_and_support_reopens_it(
    client: TestClient,
    engine: Engine,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    embedder: FakeEmbedder,
    clock: FakeClock,
    scheduler: FakeScheduler,
    seeded_settings: dict[str, Any],
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)
    publish_pleasing_and_avoidance(engine, embedder)
    have_two_conversations(
        client,
        chat_model,
        clock,
        scheduler,
        seeded_settings,
        formulation_answer(proposed(evidence={1: "supports", 2: "unclear"})),
    )
    clock.advance(timedelta(days=2))
    chat_model.script_formulations(
        formulation_answer(
            proposed(knowledge=None, evidence={3: "contradicts", 4: "contradicts"})
        )
    )
    end_conversation(
        client,
        chat_model,
        clock,
        scheduler,
        seeded_settings,
        BOSS_STORY,
        observation_answer(
            observed("I told him no this time"),
            observed("My boss asked me to cover the weekend", type="experience"),
        ),
        pattern_answer(
            links=[
                {
                    "observation": 1,
                    "pattern": 1,
                    "stance": "contradicts",
                    "reasoning": "x",
                },
                {"observation": 2, "pattern": 1, "stance": "unclear", "reasoning": "x"},
            ]
        ),
    )
    assert [item["status"] for item in stored_formulations(engine)] == ["set_aside"]

    for said, quote in [
        (FRIEND_STORY, "I agreed again"),
        (
            "My neighbour asked me to mind her dog all week and I said fine",
            "I said fine",
        ),
    ]:
        have_another_conversation(
            client,
            chat_model,
            clock,
            scheduler,
            seeded_settings,
            said,
            quote,
            formulations=formulation_answer(
                proposed(knowledge=None, evidence={5: "supports", 6: "supports"})
            ),
        )

    assert [item["status"] for item in stored_formulations(engine)] == ["hypothesised"]
    assert len(chat_model.formulation_calls) == 4


def test_a_rejected_formulation_is_never_updated_or_reopened(
    client: TestClient,
    engine: Engine,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    embedder: FakeEmbedder,
    clock: FakeClock,
    scheduler: FakeScheduler,
    seeded_settings: dict[str, Any],
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)
    pleasing, avoidance = publish_pleasing_and_avoidance(engine, embedder)
    have_two_conversations(
        client,
        chat_model,
        clock,
        scheduler,
        seeded_settings,
        formulation_answer(proposed()),
    )
    with engine.begin() as connection:
        connection.execute(
            text(
                "UPDATE formulations SET status = 'set_aside', rejected_at = :now, "
                "shared_at = :now"
            ),
            {"now": clock.now()},
        )

    have_another_conversation(
        client,
        chat_model,
        clock,
        scheduler,
        seeded_settings,
        FRIEND_STORY,
        "I agreed again",
        formulations=formulation_answer(
            proposed(
                knowledge=1,
                evidence={1: "supports", 3: "supports"},
                hypothesis=AVOIDANCE_HYPOTHESIS,
            )
        ),
    )

    shown = chat_model.formulation_calls[-1].history[0].text
    assert "This Pattern has no Formulation yet." in shown
    assert "(set aside; they said it isn't them)" in shown
    assert "[1] Experiential avoidance" in shown
    assert "People-pleasing (mechanism, knowledge version" not in shown
    assert {
        (item["hypothesis"], item["knowledge_version_id"], item["status"])
        for item in stored_formulations(engine)
    } == {
        (PLEASING_HYPOTHESIS, pleasing, "set_aside"),
        (AVOIDANCE_HYPOTHESIS, avoidance, "hypothesised"),
    }


def test_the_call_cap_holds_and_the_rest_wait_for_the_next_conversation_end(
    client: TestClient,
    engine: Engine,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    embedder: FakeEmbedder,
    clock: FakeClock,
    scheduler: FakeScheduler,
    seeded_settings: dict[str, Any],
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)
    publish_pleasing_and_avoidance(engine, embedder)
    set_settings(client, auth_verifier, {"formulation_calls_per_conversation_end": 1})
    end_conversation(
        client,
        chat_model,
        clock,
        scheduler,
        seeded_settings,
        DEADLINE_STORY,
        observation_answer(
            observed("I stayed late and said nothing"),
            observed("My manager moved the deadline again", type="experience"),
        ),
    )
    clock.advance(timedelta(days=2))
    chat_model.script_formulations(
        formulation_answer(proposed(knowledge=1)),
        formulation_answer(proposed(knowledge=2, hypothesis=AVOIDANCE_HYPOTHESIS)),
    )
    end_conversation(
        client,
        chat_model,
        clock,
        scheduler,
        seeded_settings,
        SISTER_STORY,
        observation_answer(
            observed("I said yes like always"),
            observed("My sister asked me to cover her shift again", type="experience"),
        ),
        pattern_answer(
            new_patterns=[
                says_yes_pattern(1, 3),
                {**says_yes_pattern(2, 4), "name": "Others keep asking"},
            ]
        ),
    )

    assert len(chat_model.formulation_calls) == 1
    assert len(stored_formulations(engine)) == 1
    assert [
        pattern_checked_at(engine, name)
        for name in ("Goes along, says nothing", "Others keep asking")
    ].count(None) == 1

    clock.advance(timedelta(days=1))
    end_conversation(
        client,
        chat_model,
        clock,
        scheduler,
        seeded_settings,
        "I think I want to learn to bake bread this winter",
        observation_answer(
            observed("I want to learn to bake bread", type="intention", situation=None)
        ),
        pattern_answer(),
    )

    assert len(chat_model.formulation_calls) == 2
    assert {item["pattern_name"] for item in stored_formulations(engine)} == {
        "Goes along, says nothing",
        "Others keep asking",
    }


def store_open_formulations(engine: Engine, version_id: UUID, count: int) -> None:
    """Give the one User some open Formulations, each of its own older Pattern."""
    with engine.begin() as connection:
        user_id = connection.execute(text("SELECT id FROM users")).scalar_one()
        for number in range(count):
            pattern_id = uuid4()
            now = datetime(2026, 11, 1, tzinfo=UTC) + timedelta(minutes=number)
            connection.execute(
                text(
                    "INSERT INTO patterns (id, user_id, name, description, "
                    "situation, response, status, embedding, first_observed_at, "
                    "last_observed_at, created_at, updated_at) VALUES (:id, "
                    ":user_id, :name, 'An older Pattern.', 'Some situation', "
                    "'Some response', 'emerging', "
                    "array_fill(0::real, ARRAY[384])::vector, :now, :now, :now, :now)"
                ),
                {
                    "id": pattern_id,
                    "user_id": user_id,
                    "name": f"Older Pattern {number}",
                    "now": now,
                },
            )
            connection.execute(
                text(
                    "INSERT INTO formulations (id, user_id, pattern_id, "
                    "knowledge_version_id, hypothesis, reasoning, missing_evidence, "
                    "exploration_questions, status, created_at, updated_at) VALUES "
                    "(:id, :user_id, :pattern_id, :version, :hypothesis, "
                    "'Their words.', '{}', '{}', 'hypothesised', :now, :now)"
                ),
                {
                    "id": uuid4(),
                    "user_id": user_id,
                    "pattern_id": pattern_id,
                    "version": version_id,
                    "hypothesis": f"An older hypothesis {number}",
                    "now": now,
                },
            )


def test_a_user_with_five_open_formulations_still_gets_a_new_one(
    client: TestClient,
    engine: Engine,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    embedder: FakeEmbedder,
    clock: FakeClock,
    scheduler: FakeScheduler,
    seeded_settings: dict[str, Any],
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)
    pleasing, _ = publish_pleasing_and_avoidance(engine, embedder)
    store_open_formulations(engine, pleasing, 5)

    have_two_conversations(
        client,
        chat_model,
        clock,
        scheduler,
        seeded_settings,
        formulation_answer(proposed(knowledge=1)),
    )

    hypotheses = [item["hypothesis"] for item in stored_formulations(engine)]
    assert len(hypotheses) == 6
    assert PLEASING_HYPOTHESIS in hypotheses
    assert pattern_checked_at(engine, "Goes along, says nothing") is not None
    [call] = chat_model.formulation_calls
    assert "[5] an older hypothesis 4: An older hypothesis 4 Scope: not written" in (
        call.history[0].text
    )


def test_a_first_formulation_matching_another_patterns_open_one_adds_to_it(
    client: TestClient,
    engine: Engine,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    embedder: FakeEmbedder,
    clock: FakeClock,
    scheduler: FakeScheduler,
    seeded_settings: dict[str, Any],
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)
    pleasing, _ = publish_pleasing_and_avoidance(engine, embedder)
    store_open_formulations(engine, pleasing, 2)
    with engine.begin() as connection:
        connection.execute(
            text(
                "UPDATE formulations SET scope = 'their friend group' "
                "WHERE hypothesis = 'An older hypothesis 1'"
            )
        )

    have_two_conversations(
        client,
        chat_model,
        clock,
        scheduler,
        seeded_settings,
        formulation_answer(
            proposed(
                knowledge=None,
                hypothesis=PLEASING_HYPOTHESIS,
                plain_name="going along with friends",
                scope="their friend group, and at work",
            ),
            adds_to=2,
        ),
    )

    [call] = chat_model.formulation_calls
    assert "[2] an older hypothesis 1: An older hypothesis 1 Scope: their friend " in (
        call.history[0].text
    )
    by_pattern = {item["pattern_name"]: item for item in stored_formulations(engine)}
    assert set(by_pattern) == {"Older Pattern 0", "Older Pattern 1"}
    assert by_pattern["Older Pattern 0"]["hypothesis"] == "An older hypothesis 0"
    added_to = by_pattern["Older Pattern 1"]
    assert added_to["hypothesis"] == PLEASING_HYPOTHESIS
    assert added_to["plain_name"] == "going along with friends"
    assert added_to["scope"] == "their friend group, and at work"
    assert added_to["knowledge_version_id"] == pleasing
    assert stored_formulation_evidence(engine) == [
        (PLEASING_HYPOTHESIS, "I stayed late and said nothing", "supports"),
        (PLEASING_HYPOTHESIS, "I said yes like always", "supports"),
    ]
    assert pattern_checked_at(engine, "Goes along, says nothing") is not None


def pattern_checked_at(engine: Engine, name: str) -> datetime | None:
    """When the Formulation step last checked the named Pattern; None for never."""
    with engine.connect() as connection:
        checked_at: datetime | None = connection.execute(
            text("SELECT formulation_checked_at FROM patterns WHERE name = :name"),
            {"name": name},
        ).scalar_one()
        return checked_at


def test_a_failing_formulation_call_is_logged_and_the_rest_of_the_end_still_runs(
    client: TestClient,
    engine: Engine,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    embedder: FakeEmbedder,
    clock: FakeClock,
    scheduler: FakeScheduler,
    seeded_settings: dict[str, Any],
    caplog: pytest.LogCaptureFixture,
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)
    publish_pleasing_and_avoidance(engine, embedder)

    have_two_conversations(
        client,
        chat_model,
        clock,
        scheduler,
        seeded_settings,
        RuntimeError("model down"),
    )

    assert "A Formulation call failed" in caplog.text
    assert stored_formulations(engine) == []
    assert chat_model.call_order[-1] == "portrait"


def test_deleting_a_pattern_deletes_its_formulations(
    client: TestClient,
    engine: Engine,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    embedder: FakeEmbedder,
    clock: FakeClock,
    scheduler: FakeScheduler,
    seeded_settings: dict[str, Any],
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)
    headers = auth_headers(auth_verifier, "user_maya")
    publish_pleasing_and_avoidance(engine, embedder)
    have_two_conversations(
        client,
        chat_model,
        clock,
        scheduler,
        seeded_settings,
        formulation_answer(proposed()),
    )
    [pattern] = client.get("/api/patterns", headers=headers).json()["patterns"]

    response = client.delete(f"/api/patterns/{pattern['id']}", headers=headers)

    assert response.status_code == 204
    assert stored_formulations(engine) == []
    assert stored_formulation_evidence(engine) == []


@pytest.mark.parametrize("path", ["/api/me/data", "/api/me"])
def test_delete_my_data_and_account_deletion_clear_formulations_and_evidence(
    client: TestClient,
    engine: Engine,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    embedder: FakeEmbedder,
    clock: FakeClock,
    scheduler: FakeScheduler,
    seeded_settings: dict[str, Any],
    path: str,
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)
    headers = auth_headers(auth_verifier, "user_maya")
    publish_pleasing_and_avoidance(engine, embedder)
    have_two_conversations(
        client,
        chat_model,
        clock,
        scheduler,
        seeded_settings,
        formulation_answer(proposed()),
    )
    assert len(stored_formulation_evidence(engine)) == 2

    response = client.delete(path, headers=headers)

    assert response.status_code == 204
    with engine.connect() as connection:
        assert connection.execute(
            text(
                "SELECT (SELECT count(*) FROM formulations), "
                "(SELECT count(*) FROM formulation_evidence)"
            )
        ).one() == (0, 0)


def test_a_knowledge_version_a_formulation_links_cannot_be_deleted(
    client: TestClient,
    engine: Engine,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    embedder: FakeEmbedder,
    clock: FakeClock,
    scheduler: FakeScheduler,
    seeded_settings: dict[str, Any],
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)
    publish_pleasing_and_avoidance(engine, embedder)
    have_two_conversations(
        client,
        chat_model,
        clock,
        scheduler,
        seeded_settings,
        formulation_answer(proposed()),
    )

    with pytest.raises(IntegrityError), engine.begin() as connection:
        connection.execute(text("DELETE FROM knowledge_items"))


def test_the_admin_user_page_gets_counts_per_status_and_never_content(
    client: TestClient,
    engine: Engine,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    embedder: FakeEmbedder,
    clock: FakeClock,
    scheduler: FakeScheduler,
    seeded_settings: dict[str, Any],
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)
    publish_pleasing_and_avoidance(engine, embedder)
    have_two_conversations(
        client,
        chat_model,
        clock,
        scheduler,
        seeded_settings,
        formulation_answer(
            proposed(knowledge=1),
            proposed(knowledge=2, hypothesis=AVOIDANCE_HYPOTHESIS),
        ),
    )
    with engine.begin() as connection:
        connection.execute(
            text(
                "UPDATE formulations SET status = 'exploring', shared_at = now() "
                "WHERE hypothesis = :hypothesis"
            ),
            {"hypothesis": AVOIDANCE_HYPOTHESIS},
        )

    response = client.get(
        "/api/admin/users", headers=owner_headers(client, auth_verifier)
    )

    rows = {row["email"]: row for row in response.json()["users"]}
    maya = rows["user_maya@example.com"]
    assert maya["observation_count"] == 2
    assert maya["pattern_count"] == 1
    assert maya["formulation_counts"] == {
        "hypothesised": 1,
        "exploring": 1,
        "supported_and_relevant": 0,
        "set_aside": 0,
    }
    assert "go along" not in response.text
    assert "said nothing" not in response.text
    owner = next(row for row in rows.values() if row["role"] == "admin")
    assert owner["observation_count"] == 0
    assert owner["formulation_counts"]["hypothesised"] == 0


def test_the_formulation_call_shows_in_an_admins_own_trace(
    client: TestClient,
    engine: Engine,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    embedder: FakeEmbedder,
    clock: FakeClock,
    scheduler: FakeScheduler,
    seeded_settings: dict[str, Any],
) -> None:
    admin = connect_owner_telegram(client, auth_verifier, chat_channel)
    publish_pleasing_and_avoidance(engine, embedder)
    chat_model.script_observations(
        observation_answer(observed("I stayed late and said nothing")),
        observation_answer(observed("I said yes like always")),
    )
    chat_model.script_patterns(
        pattern_answer(), pattern_answer(new_patterns=[says_yes_pattern(1, 2)])
    )
    chat_model.script_formulations(formulation_answer(proposed()))
    for said in (DEADLINE_STORY, SISTER_STORY):
        chat_model.script("mm, I hear you")
        send_to_webhook(client, telegram_text_update(said, OWNER_TELEGRAM_USER_ID))
        clock.advance(quiet_gap(seeded_settings) + timedelta(days=1))
        chat_model.script_processing(processing_answer(summary="Talked.", mood="tired"))
        scheduler.tick()

    [trace] = list_traces(client, admin, step="formulations")
    assert trace["kind"] == "conversation_end"
    assert trace["has_content"] is True
    calls = open_trace(client, admin, trace["trace_id"])["calls"]
    steps = [call["step"] for call in calls]
    assert steps.index("patterns") < steps.index("formulations")
    formulation_call = next(call for call in calls if call["step"] == "formulations")
    content = formulation_call["content"]
    assert content["instructions"] == seeded_settings["formulation_prompt"]
    assert "Goes along, says nothing" in content["history"][0]["text"]
    assert [tool["name"] for tool in content["tools_offered"]] == ["past_day"]
    assert PLEASING_HYPOTHESIS in content["response"]


def test_formulation_settings_are_admin_set(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    seeded_settings: dict[str, Any],
) -> None:
    assert seeded_settings["formulation_calls_per_conversation_end"] == 3
    assert seeded_settings["formulation_knowledge_entries"] == 5
    assert seeded_settings["formulations_open_per_pattern"] == 2
    assert "formulations_open_per_user" not in seeded_settings
    assert seeded_settings["formulation_thinking"] is True

    set_settings(
        client,
        auth_verifier,
        {
            "formulation_calls_per_conversation_end": 5,
            "formulation_knowledge_entries": 8,
            "formulations_open_per_pattern": 3,
            "formulation_prompt": "A new Formulation prompt.",
        },
    )


def test_the_knowledge_search_size_is_admin_set(
    client: TestClient,
    engine: Engine,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    embedder: FakeEmbedder,
    clock: FakeClock,
    scheduler: FakeScheduler,
    seeded_settings: dict[str, Any],
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)
    publish_pleasing_and_avoidance(engine, embedder)
    set_settings(client, auth_verifier, {"formulation_knowledge_entries": 1})

    have_two_conversations(
        client,
        chat_model,
        clock,
        scheduler,
        seeded_settings,
        formulation_answer(proposed(knowledge=2)),
    )

    shown = chat_model.formulation_calls[0].history[0].text
    assert "[1] People-pleasing" in shown
    assert "[2]" not in shown.split("Knowledge entries you may link")[1]
    assert stored_formulations(engine) == []


def test_the_formulation_call_is_shown_each_framework_once_with_its_limitations(
    client: TestClient,
    engine: Engine,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    embedder: FakeEmbedder,
    clock: FakeClock,
    scheduler: FakeScheduler,
    seeded_settings: dict[str, Any],
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)
    publish_pleasing_and_avoidance(engine, embedder)
    with engine.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO frameworks (slug, name, domain, description, purpose, "
                "limitations) VALUES ('cbt', 'Cognitive behavioural therapy', "
                "'psychology', 'Thoughts, feelings and actions keep each other "
                "going.', 'Shows what keeps a habit going now.', 'It cannot say "
                "where a habit came from; never assume a childhood cause.')"
            )
        )
        connection.execute(
            text(
                "UPDATE knowledge_items SET framework_id = "
                "(SELECT id FROM frameworks WHERE slug = 'cbt')"
            )
        )

    have_two_conversations(client, chat_model, clock, scheduler, seeded_settings)

    shown = chat_model.formulation_calls[0].history[0].text
    frameworks = shown.split("The frameworks these entries come from:\n")[1]
    assert frameworks.startswith(
        "Cognitive behavioural therapy\n"
        "What it proposes: Thoughts, feelings and actions keep each other going.\n"
        "What Zeph can understand through it: Shows what keeps a habit going now.\n"
        "What it can't explain, and what not to assume: It cannot say where a "
        "habit came from; never assume a childhood cause.\n\n"
        "What Zeph remembers about them:"
    )
    assert shown.count("never assume a childhood cause") == 1
    prompt = " ".join(seeded_settings["formulation_prompt"].split())
    assert "respect its limitations" in prompt


def test_a_formulation_shared_meanwhile_is_not_removed_by_a_replacement(
    client: TestClient,
    engine: Engine,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    embedder: FakeEmbedder,
    clock: FakeClock,
    scheduler: FakeScheduler,
    seeded_settings: dict[str, Any],
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)
    publish_pleasing_and_avoidance(engine, embedder)
    have_two_conversations(
        client,
        chat_model,
        clock,
        scheduler,
        seeded_settings,
        formulation_answer(
            proposed(knowledge=1),
            proposed(knowledge=2, hypothesis=AVOIDANCE_HYPOTHESIS),
        ),
    )
    hypothesised, shared = (item["id"] for item in stored_formulations(engine))
    with engine.begin() as connection:
        connection.execute(
            text("UPDATE formulations SET status = 'exploring' WHERE id = :id"),
            {"id": shared},
        )

    build_postgres_repositories(engine).formulations.save_changes(
        FormulationChanges(removed_ids=(hypothesised, shared))
    )

    assert [item["id"] for item in stored_formulations(engine)] == [shared]
