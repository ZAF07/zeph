import json
import logging
from datetime import timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, text

from tests.fakes import (
    FakeAuthVerifier,
    FakeChatChannel,
    FakeClock,
    FakeEmbedder,
    FakeScheduler,
    ScriptedChatModel,
)
from tests.telegram_helpers import (
    auth_headers,
    connect_telegram,
    owner_headers,
    send_to_webhook,
    telegram_text_update,
)
from tests.test_older_summaries import set_settings
from tests.test_post_conversation import (
    have_conversation,
    processing_answer,
    quiet_gap,
)

DEADLINE_STORY = "My manager moved the deadline again so I stayed late and said nothing"
SISTER_STORY = "My sister asked me to cover her shift again and I said yes like always"
SMALL_TALK = "morning! what a rainy day"


def observation_answer(*observations: dict[str, Any]) -> str:
    """Build the JSON the Observation model answers with."""
    return json.dumps({"observations": list(observations)})


def observed(quote: str, message: int = 1, **changes: Any) -> dict[str, Any]:
    """Build an Observation as the model writes it."""
    return {
        "message": message,
        "type": "behaviour",
        "description": "They went along with more work instead of saying no.",
        "quote": quote,
        "situation": "Someone asked more of them than they wanted to give",
        **changes,
    }


def pattern_answer(
    links: list[dict[str, Any]] | None = None,
    new_patterns: list[dict[str, Any]] | None = None,
) -> str:
    """Build the JSON the Pattern model answers with."""
    return json.dumps({"links": links or [], "new_patterns": new_patterns or []})


def says_yes_pattern(*observation_numbers: int) -> dict[str, Any]:
    """Build a new Pattern as the model writes it, resting on some Observations."""
    return {
        "name": "Goes along, says nothing",
        "description": "They take on what is asked and keep quiet about the cost.",
        "situation": "Someone asks more of them than they want to give",
        "response": "They go along with it and say nothing",
        "observations": [
            {"observation": number, "reasoning": "Asked for more; went along."}
            for number in observation_numbers
        ],
    }


def end_conversation(
    client: TestClient,
    chat_model: ScriptedChatModel,
    clock: FakeClock,
    scheduler: FakeScheduler,
    seeded_settings: dict[str, Any],
    said: str,
    observations: str | Exception | None = None,
    patterns: str | Exception | None = None,
) -> None:
    """Have a one-message Conversation whose end gets the scripted answers."""
    if observations is not None:
        chat_model.script_observations(observations)
    if patterns is not None:
        chat_model.script_patterns(patterns)
    have_conversation(
        client,
        chat_model,
        clock,
        scheduler,
        seeded_settings,
        said,
        processing_answer(summary="Talked about their day.", mood="tired"),
    )


def stored_observations(engine: Engine) -> list[dict[str, Any]]:
    """Every stored Observation with its message's text, oldest first."""
    with engine.connect() as connection:
        rows = connection.execute(
            text(
                "SELECT o.type, o.description, o.source_excerpt, o.situation, "
                "o.emotion, o.message_id, m.content AS message_content "
                "FROM observations o "
                "LEFT JOIN conversation_messages m ON m.id = o.message_id "
                "ORDER BY o.occurred_at, o.created_at"
            )
        ).mappings()
        return [dict(row) for row in rows]


def stored_evidence(engine: Engine) -> list[tuple[str, str, str]]:
    """Every evidence link: the Pattern's name, the quote and the stance."""
    with engine.connect() as connection:
        rows = connection.execute(
            text(
                "SELECT p.name, o.source_excerpt, e.stance "
                "FROM pattern_evidence e "
                "JOIN patterns p ON p.id = e.pattern_id "
                "JOIN observations o ON o.id = e.observation_id "
                "ORDER BY o.occurred_at"
            )
        ).all()
        return [(row.name, row.source_excerpt, row.stance) for row in rows]


def patterns_on_dashboard(
    client: TestClient, headers: dict[str, str]
) -> list[dict[str, Any]]:
    """List the User's Patterns through the Dashboard API."""
    response = client.get("/api/patterns", headers=headers)
    assert response.status_code == 200
    patterns: list[dict[str, Any]] = response.json()["patterns"]
    return patterns


def have_two_conversations_that_make_a_pattern(
    client: TestClient,
    chat_model: ScriptedChatModel,
    clock: FakeClock,
    scheduler: FakeScheduler,
    seeded_settings: dict[str, Any],
) -> None:
    """End two Conversations with similar stories; the second starts a Pattern."""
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


def test_a_meaningful_story_is_stored_with_its_message_type_and_exact_quote(
    client: TestClient,
    engine: Engine,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    clock: FakeClock,
    scheduler: FakeScheduler,
    seeded_settings: dict[str, Any],
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)
    chat_model.script("morning to you")
    send_to_webhook(client, telegram_text_update(SMALL_TALK))

    end_conversation(
        client,
        chat_model,
        clock,
        scheduler,
        seeded_settings,
        DEADLINE_STORY,
        observation_answer(
            observed("I stayed late and said nothing", message=2, emotion="resentful")
        ),
    )

    [call] = chat_model.observation_calls
    shown = call.history[0].text
    assert f"[1] Person: {SMALL_TALK}" in shown
    assert "Zeph: morning to you" in shown
    assert f"[2] Person: {DEADLINE_STORY}" in shown
    [observation] = stored_observations(engine)
    assert observation["type"] == "behaviour"
    assert observation["source_excerpt"] == "I stayed late and said nothing"
    assert observation["message_content"] == DEADLINE_STORY
    assert observation["emotion"] == "resentful"
    assert (
        observation["situation"]
        == "Someone asked more of them than they wanted to give"
    )


def test_small_talk_stores_no_observation_and_makes_no_pattern_call(
    client: TestClient,
    engine: Engine,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    clock: FakeClock,
    scheduler: FakeScheduler,
    seeded_settings: dict[str, Any],
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)

    end_conversation(
        client,
        chat_model,
        clock,
        scheduler,
        seeded_settings,
        SMALL_TALK,
        observation_answer(),
    )

    assert len(chat_model.observation_calls) == 1
    assert chat_model.pattern_calls == []
    assert stored_observations(engine) == []


def test_an_observation_misquoting_its_message_is_dropped_and_the_rest_are_kept(
    client: TestClient,
    engine: Engine,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    clock: FakeClock,
    scheduler: FakeScheduler,
    seeded_settings: dict[str, Any],
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)

    end_conversation(
        client,
        chat_model,
        clock,
        scheduler,
        seeded_settings,
        DEADLINE_STORY,
        observation_answer(
            observed("I stayed late and kept quiet"),
            observed("My manager moved the deadline again", type="experience"),
        ),
    )

    assert [item["source_excerpt"] for item in stored_observations(engine)] == [
        "My manager moved the deadline again"
    ]


def test_the_observation_step_runs_after_life_threads_and_before_curiosities(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    clock: FakeClock,
    scheduler: FakeScheduler,
    seeded_settings: dict[str, Any],
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)

    end_conversation(
        client,
        chat_model,
        clock,
        scheduler,
        seeded_settings,
        DEADLINE_STORY,
        observation_answer(observed("I stayed late and said nothing")),
    )

    end_steps = [
        step
        for step in chat_model.call_order
        if step in {"thread_keeping", "observations", "patterns", "curiosity_keeping"}
    ]
    assert end_steps == [
        "thread_keeping",
        "observations",
        "patterns",
        "curiosity_keeping",
    ]


def test_two_similar_observations_from_two_conversations_make_one_emerging_pattern(
    client: TestClient,
    engine: Engine,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    clock: FakeClock,
    scheduler: FakeScheduler,
    seeded_settings: dict[str, Any],
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)
    headers = auth_headers(auth_verifier, "user_maya")

    have_two_conversations_that_make_a_pattern(
        client, chat_model, clock, scheduler, seeded_settings
    )

    first_call, second_call = chat_model.pattern_calls
    assert "Earlier Observations closest in meaning:\nNone." in (
        first_call.history[0].text
    )
    shown = second_call.history[0].text
    assert "[1] " in shown and 'Their words: "I said yes like always"' in shown
    assert 'Their words: "I stayed late and said nothing"' in shown
    assert shown.index("I said yes like always") < shown.index(
        "Earlier Observations closest in meaning"
    )
    assert shown.index("Earlier Observations closest in meaning") < shown.index(
        "I stayed late and said nothing"
    )
    assert "Their Patterns so far:\nNone yet." in shown
    [pattern] = patterns_on_dashboard(client, headers)
    assert pattern == {
        "id": pattern["id"],
        "name": "Goes along, says nothing",
        "description": "They take on what is asked and keep quiet about the cost.",
        "situation": "Someone asks more of them than they want to give",
        "response": "They go along with it and say nothing",
        "status": "emerging",
    }
    assert stored_evidence(engine) == [
        ("Goes along, says nothing", "I stayed late and said nothing", "supports"),
        ("Goes along, says nothing", "I said yes like always", "supports"),
    ]


def test_a_later_observation_is_linked_to_the_pattern_it_is_shown(
    client: TestClient,
    engine: Engine,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    clock: FakeClock,
    scheduler: FakeScheduler,
    seeded_settings: dict[str, Any],
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)
    have_two_conversations_that_make_a_pattern(
        client, chat_model, clock, scheduler, seeded_settings
    )
    clock.advance(timedelta(days=1))

    end_conversation(
        client,
        chat_model,
        clock,
        scheduler,
        seeded_settings,
        "This time I told my manager no and went home on time",
        observation_answer(observed("I told my manager no")),
        pattern_answer(
            links=[
                {
                    "observation": 1,
                    "pattern": 1,
                    "stance": "contradicts",
                    "reasoning": "Asked for more; said no this time.",
                }
            ]
        ),
    )

    shown = chat_model.pattern_calls[-1].history[0].text
    assert "[1] Goes along, says nothing (emerging):" in shown
    assert "Already linked: supports Pattern [1]." in shown
    assert stored_evidence(engine)[-1] == (
        "Goes along, says nothing",
        "I told my manager no",
        "contradicts",
    )


def test_message_retention_empties_the_message_link_and_keeps_the_quote(
    client: TestClient,
    engine: Engine,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    clock: FakeClock,
    scheduler: FakeScheduler,
    seeded_settings: dict[str, Any],
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)
    end_conversation(
        client,
        chat_model,
        clock,
        scheduler,
        seeded_settings,
        DEADLINE_STORY,
        observation_answer(observed("I stayed late and said nothing")),
    )
    [before] = stored_observations(engine)
    assert before["message_id"] is not None

    clock.advance(timedelta(days=seeded_settings["message_retention_days"] + 1))
    scheduler.tick()

    [after] = stored_observations(engine)
    assert after["message_id"] is None
    assert after["message_content"] is None
    assert after["source_excerpt"] == "I stayed late and said nothing"


def test_a_pattern_fades_without_new_support_and_comes_back_with_it(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    clock: FakeClock,
    scheduler: FakeScheduler,
    seeded_settings: dict[str, Any],
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)
    headers = auth_headers(auth_verifier, "user_maya")
    set_settings(client, auth_verifier, {"pattern_fade_days": 30})
    have_two_conversations_that_make_a_pattern(
        client, chat_model, clock, scheduler, seeded_settings
    )
    clock.advance(timedelta(days=31))

    end_conversation(client, chat_model, clock, scheduler, seeded_settings, SMALL_TALK)

    assert len(chat_model.pattern_calls) == 2
    assert [item["status"] for item in patterns_on_dashboard(client, headers)] == [
        "faded"
    ]

    end_conversation(
        client,
        chat_model,
        clock,
        scheduler,
        seeded_settings,
        "I said yes to the weekend shift again",
        observation_answer(observed("I said yes to the weekend shift again")),
        pattern_answer(
            links=[
                {
                    "observation": 1,
                    "pattern": 1,
                    "stance": "supports",
                    "reasoning": "Asked for more; went along.",
                }
            ]
        ),
    )

    assert [item["status"] for item in patterns_on_dashboard(client, headers)] == [
        "emerging"
    ]


def test_a_deleted_pattern_takes_the_observations_only_it_rested_on(
    client: TestClient,
    engine: Engine,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    clock: FakeClock,
    scheduler: FakeScheduler,
    seeded_settings: dict[str, Any],
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)
    headers = auth_headers(auth_verifier, "user_maya")
    have_two_conversations_that_make_a_pattern(
        client, chat_model, clock, scheduler, seeded_settings
    )
    [pattern] = patterns_on_dashboard(client, headers)

    response = client.delete(f"/api/patterns/{pattern['id']}", headers=headers)

    assert response.status_code == 204
    assert patterns_on_dashboard(client, headers) == []
    assert stored_evidence(engine) == []
    assert stored_observations(engine) == []
    again = client.delete(f"/api/patterns/{pattern['id']}", headers=headers)
    assert again.status_code == 404


def test_a_pattern_shows_as_faded_to_a_user_who_has_gone_quiet(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    clock: FakeClock,
    scheduler: FakeScheduler,
    seeded_settings: dict[str, Any],
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)
    headers = auth_headers(auth_verifier, "user_maya")
    have_two_conversations_that_make_a_pattern(
        client, chat_model, clock, scheduler, seeded_settings
    )

    clock.advance(timedelta(days=seeded_settings["pattern_fade_days"] + 1))

    assert [item["status"] for item in patterns_on_dashboard(client, headers)] == [
        "faded"
    ]


def test_one_conversation_alone_never_starts_a_pattern(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    clock: FakeClock,
    scheduler: FakeScheduler,
    seeded_settings: dict[str, Any],
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)
    headers = auth_headers(auth_verifier, "user_maya")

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
        pattern_answer(new_patterns=[says_yes_pattern(1, 2)]),
    )

    assert len(chat_model.pattern_calls) == 1
    assert patterns_on_dashboard(client, headers) == []


LET_DOWN_STORY = (
    "My daughter didn't visit once when I was in hospital in March. "
    "And my twin forgot my birthday last week. Most people don't care."
)
DAUGHTER_QUOTE = "My daughter didn't visit once when I was in hospital in March"
TWIN_QUOTE = "my twin forgot my birthday last week"
BELIEF_QUOTE = "Most people don't care"


def let_down(quote: str, occasion: str | None, **changes: Any) -> dict[str, Any]:
    """Build a let-down Observation as the model writes it, with its Occasion."""
    return observed(
        quote,
        description="Someone close didn't show up for them.",
        situation="Someone close could have shown up for them",
        occasion=occasion,
        **changes,
    )


def let_down_pattern(*observation_numbers: int) -> dict[str, Any]:
    """Build the let-down Pattern as the model writes it."""
    return {
        **says_yes_pattern(*observation_numbers),
        "name": "Let down by those close",
        "situation": "Someone close could show up for them",
        "response": "They feel let down and pull away",
    }


def stored_occasions(engine: Engine) -> list[tuple[str, str | None, bool, bool]]:
    """Each Observation's quote, Occasion, whether judged, and whether a retelling."""
    with engine.connect() as connection:
        rows = connection.execute(
            text(
                "SELECT source_excerpt, occasion, occasion_judged, "
                "same_occasion_as IS NOT NULL AS told_again "
                "FROM observations ORDER BY occurred_at, created_at"
            )
        ).all()
        return [
            (row.source_excerpt, row.occasion, row.occasion_judged, row.told_again)
            for row in rows
        ]


def test_two_separate_occasions_in_one_conversation_start_an_emerging_pattern(
    client: TestClient,
    engine: Engine,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    clock: FakeClock,
    scheduler: FakeScheduler,
    seeded_settings: dict[str, Any],
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)
    headers = auth_headers(auth_verifier, "user_maya")

    end_conversation(
        client,
        chat_model,
        clock,
        scheduler,
        seeded_settings,
        LET_DOWN_STORY,
        observation_answer(
            let_down(DAUGHTER_QUOTE, "when she was in hospital in March"),
            let_down(TWIN_QUOTE, "at her birthday last week"),
            let_down(BELIEF_QUOTE, None, type="belief"),
        ),
        pattern_answer(new_patterns=[let_down_pattern(1, 2, 3)]),
    )

    shown = chat_model.pattern_calls[0].history[0].text
    assert "Occasion: when she was in hospital in March." in shown
    assert "Occasion: none (a belief or a vague line)." in shown
    assert stored_occasions(engine) == [
        (DAUGHTER_QUOTE, "when she was in hospital in March", True, False),
        (TWIN_QUOTE, "at her birthday last week", True, False),
        (BELIEF_QUOTE, None, True, False),
    ]
    [pattern] = patterns_on_dashboard(client, headers)
    assert (pattern["name"], pattern["status"]) == (
        "Let down by those close",
        "emerging",
    )


@pytest.mark.parametrize(
    ("observations", "same_occasions"),
    [
        (
            [
                let_down(DAUGHTER_QUOTE, "when she was in hospital in March"),
                let_down(TWIN_QUOTE, "when she was in hospital in March"),
            ],
            [{"observation": 2, "same_as": 1}],
        ),
        (
            [
                let_down(TWIN_QUOTE, "at her birthday last week"),
                let_down(BELIEF_QUOTE, None, type="belief"),
            ],
            [],
        ),
    ],
    ids=["same-moment-told-twice", "belief-and-one-moment"],
)
def test_one_occasion_in_one_conversation_starts_no_pattern(
    client: TestClient,
    engine: Engine,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    clock: FakeClock,
    scheduler: FakeScheduler,
    seeded_settings: dict[str, Any],
    observations: list[dict[str, Any]],
    same_occasions: list[dict[str, Any]],
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)
    headers = auth_headers(auth_verifier, "user_maya")
    chat_model.script_patterns(
        json.dumps(
            {
                "links": [],
                "same_occasions": same_occasions,
                "new_patterns": [let_down_pattern(1, 2)],
            }
        )
    )

    end_conversation(
        client,
        chat_model,
        clock,
        scheduler,
        seeded_settings,
        LET_DOWN_STORY,
        observation_answer(*observations),
    )

    assert patterns_on_dashboard(client, headers) == []
    told_again = [item[3] for item in stored_occasions(engine)]
    assert told_again == [False, bool(same_occasions)]


def test_a_moment_told_again_later_is_shown_as_the_same_moment(
    client: TestClient,
    engine: Engine,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    clock: FakeClock,
    scheduler: FakeScheduler,
    seeded_settings: dict[str, Any],
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)
    end_conversation(
        client,
        chat_model,
        clock,
        scheduler,
        seeded_settings,
        LET_DOWN_STORY,
        observation_answer(let_down(TWIN_QUOTE, "at her birthday last week")),
    )
    clock.advance(timedelta(days=2))
    retold = "I keep thinking how my twin forgot my birthday"
    chat_model.script_patterns(
        json.dumps(
            {
                "links": [],
                "same_occasions": [{"observation": 1, "same_as": 2}],
                "new_patterns": [let_down_pattern(1, 2)],
            }
        )
    )
    end_conversation(
        client,
        chat_model,
        clock,
        scheduler,
        seeded_settings,
        retold,
        observation_answer(let_down(retold, "at her birthday last week")),
    )
    clock.advance(timedelta(days=1))
    end_conversation(
        client,
        chat_model,
        clock,
        scheduler,
        seeded_settings,
        "My twin forgot my birthday, still hurts",
        observation_answer(
            let_down("My twin forgot my birthday", "at her birthday last week")
        ),
        pattern_answer(),
    )

    assert patterns_on_dashboard(client, auth_headers(auth_verifier, "user_maya")) == []
    shown = chat_model.pattern_calls[-1].history[0].text
    retold_line = next(line for line in shown.splitlines() if retold in line)
    assert "Same moment as [" in retold_line


def test_a_user_cannot_see_or_delete_another_users_pattern(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    clock: FakeClock,
    scheduler: FakeScheduler,
    seeded_settings: dict[str, Any],
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)
    maya = auth_headers(auth_verifier, "user_maya")
    have_two_conversations_that_make_a_pattern(
        client, chat_model, clock, scheduler, seeded_settings
    )
    [pattern] = patterns_on_dashboard(client, maya)
    other = owner_headers(client, auth_verifier)

    assert patterns_on_dashboard(client, other) == []
    response = client.delete(f"/api/patterns/{pattern['id']}", headers=other)

    assert response.status_code == 404
    assert len(patterns_on_dashboard(client, maya)) == 1


def test_a_failed_observation_step_is_logged_and_the_later_steps_still_run(
    client: TestClient,
    engine: Engine,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    clock: FakeClock,
    scheduler: FakeScheduler,
    seeded_settings: dict[str, Any],
    caplog: pytest.LogCaptureFixture,
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)

    with caplog.at_level(logging.ERROR):
        end_conversation(
            client,
            chat_model,
            clock,
            scheduler,
            seeded_settings,
            DEADLINE_STORY,
            RuntimeError("model down"),
        )

    assert "Could not write Observations" in caplog.text
    assert chat_model.pattern_calls == []
    assert len(chat_model.curiosity_keeping_calls) == 1
    assert stored_observations(engine) == []


def test_an_observation_that_cannot_be_embedded_is_not_stored(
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
    chat_model.script("mm, I hear you")
    send_to_webhook(client, telegram_text_update(DEADLINE_STORY))
    clock.advance(quiet_gap(seeded_settings) + timedelta(minutes=1))
    chat_model.script_processing(processing_answer(summary="A long day.", mood="flat"))
    chat_model.script_observations(
        observation_answer(observed("I stayed late and said nothing"))
    )
    embedder.failure = RuntimeError("embedder down")

    scheduler.tick()

    assert stored_observations(engine) == []
    assert chat_model.pattern_calls == []


def test_an_unreadable_answer_is_asked_again_once(
    client: TestClient,
    engine: Engine,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    clock: FakeClock,
    scheduler: FakeScheduler,
    seeded_settings: dict[str, Any],
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)
    chat_model.script_observations("sorry, what?")
    chat_model.script_patterns("hmm", "still hmm")

    end_conversation(
        client,
        chat_model,
        clock,
        scheduler,
        seeded_settings,
        DEADLINE_STORY,
        observation_answer(observed("I stayed late and said nothing")),
    )

    assert len(chat_model.observation_calls) == 2
    assert len(chat_model.pattern_calls) == 2
    assert len(stored_observations(engine)) == 1
