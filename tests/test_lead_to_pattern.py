"""A Lead with 2 Occasions is carried to a Journey (moment-to-journey issue 06).

The test User lives in Asia/Singapore (UTC+8). The clock starts on Wed 11 Nov
2026 at 17:00 Singapore time.
"""

import json
from datetime import date, timedelta
from typing import Any

from sqlalchemy import text

from companion.core.direction_rules import DUE_NOTE
from companion.core.patterns import LEADS_HEADER
from knowledge_pipeline.scripts.gaps import gap_file_text
from tests.knowledge_pipeline.helpers import EMBEDDING
from tests.knowledge_pipeline.test_gaps import gap_list_from
from tests.test_conversation_director import director_sees
from tests.test_formulation_sharing import the_user_id
from tests.test_formulations import (
    formulation_answer,
    proposed,
    publish_pleasing_and_avoidance,
    stored_formulations,
    stored_understand_journeys,
)
from tests.test_journey_manager import journey_line, unstarted_understand_journey
from tests.test_journeys import World, rows
from tests.test_leads import (
    MOMENT,
    OPENING_LINE,
    lead_aim,
    leads,
    share_the_moment,
    store_lead,
)
from tests.test_observations_and_patterns import observation_answer, observed
from tests.test_promised_topics import chat, end_chat, world, world_in_utc

__all__ = ["world", "world_in_utc"]

SITUATION = "when she needed support, her daughter and twin weren't there"
RESPONSE = "she is giving up on them"
DAUGHTER_QUOTE = "my daughter and my twin never gave back the support I gave them"
BELIEF_QUOTE = "most people around me don't really care"
FRIENDS_LINE = "my friends didn't call once when I was in hospital last year"
BIRTHDAY_STORY = (
    "so the week was long. work was mad, then the car broke down, and when "
    "my friends skipped my birthday dinner last month I just went home alone. "
    "anyway the car is fixed now"
)
BIRTHDAY_QUOTE = "my friends skipped my birthday dinner last month"
LEAD_PLAIN_NAME = "giving and getting nothing back"
OLD_PATTERN = "Preferring their own company"


def let_down(quote: str, occasion: str | None, message: int = 1) -> dict[str, Any]:
    """A let-down Observation as the model writes it, with its Occasion."""
    return observed(
        quote,
        message=message,
        description="Someone close wasn't there for them.",
        situation="They needed support from someone close",
        occasion=occasion,
    )


def lead_occasions(*numbers: int, **fields: Any) -> dict[str, Any]:
    """One Lead's Occasions as the Pattern model writes them."""
    return {
        "lead": 1,
        "observations": [
            {"observation": number, "reasoning": "Gave support, got none back."}
            for number in numbers
        ],
        **fields,
    }


def pattern_answer(
    leads: list[dict[str, Any]], links: list[dict[str, Any]] | None = None
) -> str:
    """The JSON the Pattern model answers with."""
    return json.dumps({"links": links or [], "new_patterns": [], "leads": leads})


def end_with(
    world: World,
    observations: list[dict[str, Any]],
    patterns: str,
    *formulations: str,
    curiosities: tuple[dict[str, Any], ...] = (),
) -> None:
    """End the chat with what the Observation, Pattern and other models answer."""
    world.chat_model.script_observations(observation_answer(*observations))
    world.chat_model.script_patterns(patterns)
    if formulations:
        world.chat_model.script_formulations(*formulations)
    end_chat(world, *curiosities)


def have_fauziahs_chat(world: World) -> None:
    """Share the moment, be asked, and tell a second Occasion in the same chat."""
    share_the_moment(world, lead="ask")
    chat(
        world,
        FRIENDS_LINE,
        learning_aim=lead_aim(status="learned", learned_so_far=["friends too"]),
    )


FAUZIAHS_OBSERVATIONS = [
    let_down(DAUGHTER_QUOTE, "the times she supported her daughter and twin"),
    let_down(FRIENDS_LINE, "when she was in hospital last year", message=2),
    {**let_down(BELIEF_QUOTE, None), "type": "belief"},
]


def patterns(world: World) -> list[dict[str, Any]]:
    """Every stored Pattern, oldest first."""
    return rows(world, "SELECT * FROM patterns ORDER BY created_at, name")


def evidence(world: World) -> list[tuple[str, str, str]]:
    """Every evidence link: the Pattern's name, the quote and the stance."""
    return [
        (row["name"], row["source_excerpt"], row["stance"])
        for row in rows(
            world,
            "SELECT p.name, o.source_excerpt, e.stance FROM pattern_evidence e "
            "JOIN patterns p ON p.id = e.pattern_id "
            "JOIN observations o ON o.id = e.observation_id "
            "ORDER BY p.name, o.created_at, o.source_excerpt",
        )
    ]


def store_pattern(world: World, name: str) -> None:
    """Save an older Emerging Pattern of the test User, with no evidence."""
    with world.engine.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO patterns (id, user_id, name, description, situation, "
                "response, status, embedding, first_observed_at, last_observed_at, "
                "created_at, updated_at) VALUES (gen_random_uuid(), :user_id, "
                ":name, 'An older Pattern.', 'Some situation', 'Some response', "
                "'emerging', CAST(:embedding AS vector), :now, :now, :now, :now)"
            ),
            {
                "user_id": the_user_id(world.engine),
                "name": name,
                "embedding": EMBEDDING,
                "now": world.clock.now() - timedelta(days=3),
            },
        )


def test_fauziahs_two_occasions_in_one_chat_become_a_pattern_and_a_waiting_journey(
    world: World,
) -> None:
    publish_pleasing_and_avoidance(world.engine, world.embedder)
    have_fauziahs_chat(world)

    end_with(
        world,
        FAUZIAHS_OBSERVATIONS,
        pattern_answer([lead_occasions(1, 2, 3, name="Gives, gets nothing back")]),
        formulation_answer(proposed(knowledge=1, plain_name=LEAD_PLAIN_NAME)),
    )

    shown = world.chat_model.pattern_calls[0].history[0].text
    assert f"{LEADS_HEADER}\n[1] {MOMENT}. Found so far: none." in shown
    [pattern] = patterns(world)
    assert (pattern["situation"], pattern["response"]) == (SITUATION, RESPONSE)
    assert (pattern["name"], pattern["description"]) == (
        "Gives, gets nothing back",
        MOMENT,
    )
    assert (pattern["status"], pattern["from_lead"]) == ("emerging", True)
    assert {(quote, stance) for _, quote, stance in evidence(world)} == {
        (DAUGHTER_QUOTE, "supports"),
        (FRIENDS_LINE, "supports"),
        (BELIEF_QUOTE, "supports"),
    }
    [formulation_call] = world.chat_model.formulation_calls
    assert f"Situation: {SITUATION}" in formulation_call.history[0].text
    [formulation] = stored_formulations(world.engine)
    assert formulation["pattern_name"] == "Gives, gets nothing back"
    [journey] = stored_understand_journeys(world.engine)
    assert journey["plain_name"] == LEAD_PLAIN_NAME
    assert journey["steps"][0] == "get_context:pending"
    assert leads(world) == []


def test_the_lead_born_journey_starts_before_one_with_more_evidence(
    world: World,
) -> None:
    publish_pleasing_and_avoidance(world.engine, world.embedder)
    unstarted_understand_journey(world, "saying yes to everyone", "An older why.", 5)
    have_fauziahs_chat(world)
    end_with(
        world,
        FAUZIAHS_OBSERVATIONS,
        pattern_answer([lead_occasions(1, 2)]),
        formulation_answer(proposed(knowledge=1, plain_name=LEAD_PLAIN_NAME)),
    )

    world.clock.advance(timedelta(hours=20))
    chat(world, "morning!")

    listed = director_sees(world)
    assert DUE_NOTE in journey_line(listed, LEAD_PLAIN_NAME)
    assert DUE_NOTE not in journey_line(listed, "saying yes to everyone")


def test_an_occasion_told_inside_a_long_story_in_a_later_chat_makes_the_pattern(
    world: World,
) -> None:
    share_the_moment(world, lead="ask")
    end_with(
        world,
        [let_down(DAUGHTER_QUOTE, "the times she supported her daughter and twin")],
        pattern_answer([lead_occasions(1)]),
    )
    [lead] = leads(world)
    [first_observation] = rows(world, "SELECT id FROM observations")
    assert patterns(world) == []
    assert (lead["state"], lead["occasion_ids"]) == (
        "waiting",
        [first_observation["id"]],
    )

    world.clock.advance(timedelta(hours=20))
    chat(world, BIRTHDAY_STORY, learning_aim=lead_aim(), lead="mid_story")
    end_with(
        world,
        [let_down(BIRTHDAY_QUOTE, "at her birthday dinner last month")],
        pattern_answer([lead_occasions(1)]),
    )

    shown = world.chat_model.pattern_calls[-1].history[0].text
    assert f"[1] {MOMENT}. Found so far: [2]." in shown
    [pattern] = patterns(world)
    assert (pattern["from_lead"], pattern["situation"]) == (True, SITUATION)
    assert {quote for _, quote, _ in evidence(world)} == {
        DAUGHTER_QUOTE,
        BIRTHDAY_QUOTE,
    }
    [lead] = leads(world)
    assert (lead["state"], lead["outcome"], lead["times_raised"]) == (
        "closed",
        "learned",
        0,
    )


def test_an_unclear_link_to_an_older_pattern_does_not_stop_the_leads_pattern(
    world: World,
) -> None:
    store_pattern(world, OLD_PATTERN)
    have_fauziahs_chat(world)
    filed_as_unclear = [
        {
            "observation": number,
            "pattern": 1,
            "stance": "unclear",
            "reasoning": "Could be keeping to themselves.",
        }
        for number in (1, 2)
    ]

    end_with(
        world,
        FAUZIAHS_OBSERVATIONS,
        pattern_answer([lead_occasions(1, 2)], links=filed_as_unclear),
    )

    made = {row["name"]: row["from_lead"] for row in patterns(world)}
    assert made == {OLD_PATTERN: False, "She is giving up on them": True}
    assert evidence(world) == [
        (OLD_PATTERN, DAUGHTER_QUOTE, "unclear"),
        (OLD_PATTERN, FRIENDS_LINE, "unclear"),
        ("She is giving up on them", DAUGHTER_QUOTE, "supports"),
        ("She is giving up on them", FRIENDS_LINE, "supports"),
    ]


def test_the_leads_pattern_is_checked_though_three_others_have_more_new_evidence(
    world: World,
) -> None:
    publish_pleasing_and_avoidance(world.engine, world.embedder)
    for name in ("Older one", "Older three", "Older two"):
        store_pattern(world, name)
    have_fauziahs_chat(world)
    more_evidence_each = [
        {
            "observation": observation,
            "pattern": pattern,
            "stance": "supports",
            "reasoning": "Fits.",
        }
        for pattern in (1, 2, 3)
        for observation in (1, 2, 3)
    ]

    end_with(
        world,
        FAUZIAHS_OBSERVATIONS,
        pattern_answer([lead_occasions(1, 2)], links=more_evidence_each),
        formulation_answer(proposed(knowledge=1)),
        formulation_answer(None),
        formulation_answer(None),
    )

    calls = world.chat_model.formulation_calls
    assert len(calls) == 3
    assert f"Situation: {SITUATION}" in calls[0].history[0].text
    assert [item["pattern_name"] for item in stored_formulations(world.engine)] == [
        "She is giving up on them"
    ]
    unchecked = rows(
        world, "SELECT name FROM patterns WHERE formulation_checked_at IS NULL"
    )
    assert len(unchecked) == 1
    assert unchecked[0]["name"].startswith("Older")


def test_with_no_fitting_knowledge_there_is_no_formulation_and_the_gap_is_marked(
    world: World,
) -> None:
    publish_pleasing_and_avoidance(world.engine, world.embedder)
    have_fauziahs_chat(world)

    end_with(
        world,
        FAUZIAHS_OBSERVATIONS,
        pattern_answer([lead_occasions(1, 2)]),
        formulation_answer(None),
    )

    assert len(world.chat_model.formulation_calls) == 1
    assert stored_formulations(world.engine) == []
    assert stored_understand_journeys(world.engine) == []
    [gap] = gap_list_from(world.engine)
    assert (gap.name, gap.from_lead) == ("She is giving up on them", True)
    assert "- **She is giving up on them** (from a Lead): " in gap_file_text(
        [gap], date(2026, 11, 11)
    )


def test_a_lead_the_planner_called_learned_is_kept_when_code_counts_one_occasion(
    world: World,
) -> None:
    share_the_moment(world, lead="ask")
    chat(
        world,
        "yes, people never help",
        learning_aim=lead_aim(status="learned", learned_so_far=["people never help"]),
    )

    end_with(
        world,
        [
            let_down(DAUGHTER_QUOTE, "the times she supported her daughter and twin"),
            {**let_down("people never help", None, message=2), "type": "belief"},
        ],
        pattern_answer([lead_occasions(1, 2)]),
    )

    assert patterns(world) == []
    [lead] = leads(world)
    assert (lead["state"], lead["moment"]) == ("waiting", MOMENT)
    assert len(lead["occasion_ids"]) == 2


def test_a_carried_lead_answered_with_a_vague_line_stays_for_the_next_chat(
    world: World,
) -> None:
    store_lead(world)
    chat(world, "morning!", learning_aim=lead_aim(), lead="ask")
    chat(world, "yes, people never help", learning_aim=lead_aim(status="learned"))

    end_with(
        world,
        [{**let_down("people never help", None, message=2), "type": "belief"}],
        pattern_answer([lead_occasions(1)]),
        curiosities=({"curiosity": 1, "reaction": "engaged", "outcome": "learned"},),
    )

    assert patterns(world) == []
    [lead] = leads(world)
    assert (lead["state"], lead["times_raised"]) == ("waiting", 1)
    assert len(lead["occasion_ids"]) == 1


def test_a_chat_with_no_lead_shows_the_pattern_model_no_leads(world: World) -> None:
    chat(world, OPENING_LINE)

    end_with(
        world,
        [let_down(DAUGHTER_QUOTE, "the times she supported her daughter and twin")],
        pattern_answer([lead_occasions(1)]),
    )

    assert LEADS_HEADER not in world.chat_model.pattern_calls[0].history[0].text
    assert patterns(world) == []
    assert leads(world) == []


def test_a_learned_lead_is_kept_when_the_chat_gave_no_observations(
    world: World,
) -> None:
    share_the_moment(world, lead="ask")
    chat(world, "ya it happens a lot", learning_aim=lead_aim(status="learned"))

    world.chat_model.script_observations(observation_answer())
    end_chat(world)

    assert world.chat_model.pattern_calls == []
    assert patterns(world) == []
    [lead] = leads(world)
    assert (lead["state"], lead["moment"], lead["occasion_ids"]) == (
        "waiting",
        MOMENT,
        [],
    )


def test_an_unreadable_pattern_answer_keeps_the_lead_and_what_it_found_before(
    world: World,
) -> None:
    share_the_moment(world, lead="ask")
    end_with(
        world,
        [let_down(DAUGHTER_QUOTE, "the times she supported her daughter and twin")],
        pattern_answer([lead_occasions(1)]),
    )
    world.clock.advance(timedelta(hours=20))
    chat(world, BIRTHDAY_STORY, learning_aim=lead_aim(), lead="mid_story")

    world.chat_model.script_observations(
        observation_answer(let_down(BIRTHDAY_QUOTE, "at her birthday dinner"))
    )
    world.chat_model.script_patterns("not json", "still not json")
    end_chat(world)

    assert patterns(world) == []
    [lead] = leads(world)
    assert (lead["state"], len(lead["occasion_ids"])) == ("waiting", 1)
