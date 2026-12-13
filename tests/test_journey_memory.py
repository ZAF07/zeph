from datetime import timedelta
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import text

from companion.core.models import JourneyStatus
from companion.core.understand_planner import INCONCLUSIVE_AIM
from tests.fakes import (
    FakeChatChannel,
    director_answer,
    journey_check_answer,
    stage_plan_answer,
)
from tests.test_curiosity_pace_in_replies import send
from tests.test_formulation_sharing import stored_formulation
from tests.test_journeys import World, end_now, rows, world
from tests.test_understand_stage_planner import (
    PLAIN_NAME,
    at_explore_together,
    planner_sees,
    reply_told,
    say,
    stored_journey,
)

__all__ = ["world"]

QUESTION = "When they don't reach out, what goes through your head?"
ANSWER = "I get angry and expect more"
LATER_QUESTION = "Is it the same with your family?"
POINT = "Say that a fast yes is often about the other person's mood, not theirs."
STILL_UNSURE = "honestly I still can't tell if that's me or not"


def asking(question: str = QUESTION, when: str = "now", **fields: Any) -> str:
    """A Stage Plan that plans a Journey question."""
    return stage_plan_answer(
        "Ask what goes through their head.",
        asks_question=when == "now",
        question={"text": question, "when": when, "why": "To see the reaction."}
        | fields,
    )


def questions(world: World) -> list[dict[str, Any]]:
    """The stored Journey questions, oldest first."""
    return rows(world, "SELECT * FROM journey_questions ORDER BY position")


def check_sees(world: World) -> str:
    """What the latest Journey check call was given."""
    return world.chat_model.journey_check_calls[-1].history[0].text


def test_a_question_is_asked_once_sent_then_answered_in_their_words(
    world: World,
) -> None:
    formulation_id, _ = at_explore_together(world)

    say(world, "they never text first", asking())

    [asked] = questions(world)
    assert asked["status"] == "asked" and asked["asked_at"] is not None

    say(
        world,
        f"Same thing different ways I guess. {ANSWER}",
        stage_plan_answer("Offer something back on the anger."),
        journey_check_answer(
            memory_updates={
                "answered": [
                    {"question": 1, "quote": ANSWER},
                    {"question": 1, "quote": "words they never said"},
                ],
                "words": [
                    {"quote": ANSWER, "fit": "fits", "part": "the reaction"},
                    {"quote": "words they never said", "fit": "fits", "part": "x"},
                ],
                "scope": "this group of friends, not Kris",
            }
        ),
    )

    assert f'Questions asked, not answered yet:\n- [Q1] "{QUESTION}"' in check_sees(
        world
    )
    [answered] = questions(world)
    assert (answered["status"], answered["answer"]) == ("answered", ANSWER)
    assert answered["answer_context"]["exchange"]
    seen = planner_sees(world)
    assert f'- "{QUESTION}" They said: "{ANSWER}"' in seen
    assert "Questions asked, not answered yet:\n- None." in seen
    assert f'- fits (the reaction): "{ANSWER}"' in seen
    assert "words they never said" not in seen
    assert "(Where in their life: this group of friends, not Kris)" in seen
    assert stored_formulation(world.engine, formulation_id)["scope"] == (
        "this group of friends, not Kris"
    )


def test_a_question_whose_reply_was_never_sent_stays_queued(
    world: World, chat_channel: FakeChatChannel
) -> None:
    at_explore_together(world)
    chat_channel.text_send_failures.append(RuntimeError("Telegram is down"))

    say(world, "they never text first", asking())

    assert [row["status"] for row in questions(world)] == ["queued"]

    say(world, "anyway", asking(LATER_QUESTION, when="later"))

    assert [(row["status"], row["held_reason"]) for row in questions(world)] == [
        ("queued", ""),
        ("queued", "To see the reaction."),
    ]
    assert f'- [Q2] "{LATER_QUESTION}"' not in planner_sees(world)

    say(world, "hmm", asking("", queued=2))

    assert f'- [Q2] "{LATER_QUESTION}"' in planner_sees(world)
    assert LATER_QUESTION in reply_told(world)
    assert [row["status"] for row in questions(world)] == ["queued", "asked"]


def test_knowledge_offered_is_logged_after_the_send_and_how_it_landed_is_kept(
    world: World, chat_channel: FakeChatChannel
) -> None:
    at_explore_together(world)
    offering = stage_plan_answer(
        "Explain why the yes comes so fast.", knowledge=[1], knowledge_point=POINT
    )
    chat_channel.text_send_failures.append(RuntimeError("Telegram is down"))

    say(world, "I said yes again today", offering)

    assert rows(world, "SELECT * FROM journey_knowledge_offered") == []

    say(world, "I said yes again today", offering)

    [offered] = rows(world, "SELECT * FROM journey_knowledge_offered")
    assert (offered["name"], offered["said"], offered["landed"]) == (
        "People-pleasing",
        POINT,
        "no_reaction",
    )

    say(
        world,
        "huh, that's true actually",
        stage_plan_answer("Build on it."),
        journey_check_answer(
            memory_updates={"knowledge": [{"offer": 1, "landed": "landed"}]}
        ),
    )

    assert f'- [K1] People-pleasing: "{POINT}" (no reaction yet)' in check_sees(world)
    assert f'- [K1] People-pleasing: "{POINT}" (landed)' in planner_sees(world)


def add_supporting_words(world: World, formulation_id: UUID) -> None:
    """Keep a new Observation, said now, that supports the Formulation."""
    observation_id, now = uuid4(), world.clock.now()
    with world.engine.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO observations (id, user_id, type, description, "
                "source_excerpt, embedding, occurred_at, created_at) SELECT :id, "
                "user_id, 'behaviour', 'Said yes again.', 'said yes to my sister "
                "too', array_fill(0::real, ARRAY[384])::vector, :now, :now "
                "FROM formulations WHERE id = :formulation"
            ),
            {"id": observation_id, "formulation": formulation_id, "now": now},
        )
        connection.execute(
            text(
                "INSERT INTO formulation_evidence (id, formulation_id, "
                "observation_id, stance, reasoning, created_at) VALUES "
                "(gen_random_uuid(), :formulation, :id, 'supports', 'Their "
                "words.', :now)"
            ),
            {"id": observation_id, "formulation": formulation_id, "now": now},
        )


def test_inconclusive_rests_the_journey_until_new_matching_words_are_kept(
    world: World, chat_channel: FakeChatChannel
) -> None:
    formulation_id, journey_id = at_explore_together(world)
    planners = len(world.chat_model.understand_stage_planner_calls)
    unsure = journey_check_answer("inconclusive", STILL_UNSURE, "still unsure")
    chat_channel.text_send_failures.append(RuntimeError("Telegram is down"))

    say(world, STILL_UNSURE, stage_plan_answer(), unsure)

    assert stored_journey(world, journey_id).inconclusive_at is None

    say(world, STILL_UNSURE, stage_plan_answer(), unsure)

    assert len(world.chat_model.understand_stage_planner_calls) == planners
    told = reply_told(world)
    assert INCONCLUSIVE_AIM in told and STILL_UNSURE in told
    rested = stored_journey(world, journey_id)
    assert (rested.status, rested.pause_until) == (JourneyStatus.PAUSED, None)
    assert rested.inconclusive_at is not None
    directors = len(world.chat_model.director_calls)

    send(world.client, world.chat_model, world.clock, "anyway, dinner time")
    end_now(world)

    assert len(world.chat_model.director_calls) == directors
    assert stored_journey(world, journey_id).inconclusive_at is not None

    world.clock.advance(timedelta(hours=1))
    add_supporting_words(world, formulation_id)
    send(world.client, world.chat_model, world.clock, "morning")
    end_now(world)

    woken = stored_journey(world, journey_id)
    assert (woken.status, woken.inconclusive_at) == (JourneyStatus.ACTIVE, None)
    world.chat_model.script_director(director_answer())
    send(world.client, world.chat_model, world.clock, "hey")
    listed = world.chat_model.director_calls[-1].history[0].text
    assert PLAIN_NAME in listed and "due" in listed.lower()
