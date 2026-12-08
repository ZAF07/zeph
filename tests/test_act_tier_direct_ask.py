import json
from datetime import timedelta
from typing import Any

from companion.core.act_ask import (
    NONE_FITS,
    PRACTICES_NOW,
    THEORIES_HEADER,
)
from companion.core.formulation_curiosities import MADE_AT_ONCE_NOTE
from tests.fakes import DEFAULT_FOLLOW_UP_MESSAGE, FakeChatChannel, understanding_answer
from tests.knowledge_base_helpers import add_knowledge, knowledge_version
from tests.test_curiosities import casual_planner_sees, reply_instructions
from tests.test_curiosity_pace_in_replies import send
from tests.test_formulation_sharing import (
    PLEASING_HYPOTHESIS,
    publish_pleasing,
    seed_formulation,
)
from tests.test_journey_follow_ups import (
    SINGAPORE,
    move_clock_to,
    onboard,
    sent_texts,
    singapore,
)
from tests.test_journeys import World, end_now, give_tier, rows, world
from tests.test_reflect_steps import home

__all__ = ["world"]

ASK = "what can I do about always saying yes to everyone?"
QUOTE = "always saying yes to everyone"
ABOUT = "They say yes to everyone, even when they don't want to."
AT_ONCE_HYPOTHESIS = (
    "They may say yes because someone's displeasure feels harder to bear than "
    "the cost of agreeing."
)
NO_FORMULATION_LINE = "There are a few things I could suggest you try right now."
OPEN_FORMULATIONS_LINE = "I've noticed something and have a few theories of my own."


def act_ask(**chosen: Any) -> dict[str, Any]:
    """An `act_ask` the Casual Plan writes about saying yes to everyone."""
    return {
        "case": "no_formulation",
        "about": ABOUT,
        "quote": QUOTE,
        "observation_type": "behaviour",
        "understand": None,
        "practices_now": False,
        "theory": None,
        **chosen,
    }


def publish_practice(world: World) -> None:
    """Publish a practice about saying no, close in words to the ask."""
    add_knowledge(
        world.engine,
        world.embedder,
        knowledge_version(
            "Saying no kindly",
            "A practice for saying no to everyone who asks you for yes.",
            type="practice",
        ),
    )


def at_once_answer(knowledge: int | None = 1) -> str:
    """The Formulation-made-at-once call's answer; None for none fits."""
    if knowledge is None:
        return json.dumps({"formulation": None})
    return json.dumps(
        {
            "formulation": {
                "knowledge": knowledge,
                "hypothesis": AT_ONCE_HYPOTHESIS,
                "reasoning": "They said they say yes to everyone.",
                "missing_evidence": ["What they fear if they say no"],
                "exploration_questions": ["What happens just before you say yes?"],
            }
        }
    )


def ask_for_help(world: World) -> None:
    """The Act User asks for help; the reply offers the choice."""
    send(world.client, world.chat_model, world.clock, ASK, act_ask=act_ask())


def formulations(world: World) -> list[dict[str, Any]]:
    """Every stored Formulation."""
    return rows(world, "SELECT * FROM formulations")


def observations(world: World) -> list[dict[str, Any]]:
    """Every stored Observation."""
    return rows(world, "SELECT * FROM observations")


def test_an_act_user_asking_for_help_is_shown_the_no_formulation_lines(
    world: World,
) -> None:
    give_tier(world, "act")

    shown = casual_planner_sees(world.client, world.chat_model, ASK)

    assert "If they ask you for help with something themselves" in shown
    assert NO_FORMULATION_LINE in shown
    assert OPEN_FORMULATIONS_LINE not in shown


def test_an_understand_user_asking_the_same_is_not_shown_them(world: World) -> None:
    give_tier(world, "understand")

    shown = casual_planner_sees(world.client, world.chat_model, ASK)

    assert "If they ask you for help with something themselves" not in shown
    assert NO_FORMULATION_LINE not in shown


def test_an_understand_users_act_ask_is_ignored(world: World) -> None:
    give_tier(world, "understand")
    world.chat_model.script_casual_planner(
        json.dumps(
            {
                "need": "Just chatting",
                "act_ask": act_ask(understand="now"),
            }
        )
    )

    told = reply_instructions(world.client, world.chat_model, ASK)

    assert world.chat_model.formulation_at_once_calls == []
    assert "They asked to look at why" not in told
    assert formulations(world) == observations(world) == []


def test_a_struggling_act_user_is_not_shown_them(world: World) -> None:
    give_tier(world, "act")
    world.chat_model.script_understanding(understanding_answer(struggling=True))

    shown = casual_planner_sees(world.client, world.chat_model, ASK)

    assert NO_FORMULATION_LINE not in shown


def test_the_first_ask_offers_the_choice_in_the_spirit_of_the_lines(
    world: World,
) -> None:
    give_tier(world, "act")
    world.chat_model.script_casual_planner(
        json.dumps({"need": "Just chatting", "act_ask": act_ask()})
    )

    told = reply_instructions(world.client, world.chat_model, ASK)

    assert f"They asked you for help with this: {ABOUT}" in told
    assert "ask whether they'd also like to look at why it happens first" in told
    assert NO_FORMULATION_LINE in told
    assert world.chat_model.formulation_at_once_calls == []
    assert formulations(world) == observations(world) == []


def test_start_now_keeps_an_observation_and_an_exploring_formulation_at_once(
    world: World, chat_channel: FakeChatChannel
) -> None:
    give_tier(world, "act")
    pleasing = publish_pleasing(world.engine, world.embedder)
    publish_practice(world)
    ask_for_help(world)
    world.chat_model.script_formulation_at_once(at_once_answer())
    world.clock.advance(timedelta(minutes=1))
    world.chat_model.script_casual_planner(
        json.dumps({"need": "Just chatting", "act_ask": act_ask(understand="now")})
    )

    told = reply_instructions(world.client, world.chat_model, "let's look at why now")

    [call] = world.chat_model.formulation_at_once_calls
    shown = call.history[0].text
    assert "People-pleasing" in shown
    assert "Saying no kindly" not in shown
    assert f'Their words: "{QUOTE}"' in shown
    [observation] = observations(world)
    [asked] = rows(
        world, f"SELECT * FROM conversation_messages WHERE content = '{ASK}'"
    )
    assert observation["source_excerpt"] == QUOTE
    assert observation["message_id"] == asked["id"]
    assert observation["description"] == ABOUT
    assert observation["type"] == "behaviour"
    [formulation] = formulations(world)
    assert formulation["pattern_id"] is None
    assert formulation["observation_id"] == observation["id"]
    assert formulation["knowledge_version_id"] == pleasing
    assert formulation["status"] == "exploring"
    assert formulation["shared_at"] is not None
    assert formulation["recognised_at"] is None
    [evidence] = rows(world, "SELECT * FROM formulation_evidence")
    assert (evidence["observation_id"], evidence["stance"]) == (
        observation["id"],
        "supports",
    )
    assert AT_ONCE_HYPOTHESIS in told
    assert "Tell them this possible reason now" in told


def test_this_is_me_before_it_was_told_is_not_read_as_recognised(
    world: World,
) -> None:
    give_tier(world, "act")
    publish_pleasing(world.engine, world.embedder)
    ask_for_help(world)
    world.chat_model.script_formulation_at_once(at_once_answer())
    send(
        world.client,
        world.chat_model,
        world.clock,
        "yes that's me, let's look at why now",
        act_ask=act_ask(understand="now"),
    )

    end_now(world)

    keeping = world.chat_model.curiosity_keeping_calls[-1].history[0].text
    assert f"{AT_ONCE_HYPOTHESIS}{MADE_AT_ONCE_NOTE}" in keeping
    [formulation] = formulations(world)
    assert formulation["recognised_at"] is None
    assert formulation["status"] == "exploring"


def test_at_conversation_end_the_kept_words_never_give_a_second_observation(
    world: World,
) -> None:
    give_tier(world, "act")
    publish_pleasing(world.engine, world.embedder)
    ask_for_help(world)
    world.chat_model.script_formulation_at_once(at_once_answer())
    send(
        world.client,
        world.chat_model,
        world.clock,
        "let's look at why now",
        act_ask=act_ask(understand="now"),
    )
    world.chat_model.script_observations(
        json.dumps(
            {
                "observations": [
                    {
                        "message": 1,
                        "type": "behaviour",
                        "description": "They say yes to everyone.",
                        "quote": QUOTE,
                    },
                    {
                        "message": 1,
                        "type": "intention",
                        "description": "They want to change it.",
                        "quote": "what can I do",
                    },
                ]
            }
        )
    )

    end_now(world)

    kept = sorted(row["source_excerpt"] for row in observations(world))
    assert kept == [QUOTE, "what can I do"]


def test_none_fits_makes_no_formulation_and_says_so(world: World) -> None:
    give_tier(world, "act")
    publish_pleasing(world.engine, world.embedder)
    ask_for_help(world)
    world.chat_model.script_formulation_at_once(at_once_answer(knowledge=None))
    world.clock.advance(timedelta(minutes=1))
    world.chat_model.script_casual_planner(
        json.dumps({"need": "Just chatting", "act_ask": act_ask(understand="now")})
    )

    told = reply_instructions(world.client, world.chat_model, "now please")

    assert NONE_FITS in told
    assert formulations(world) == []
    assert len(observations(world)) == 1


def test_a_link_to_knowledge_not_shown_is_refused(world: World) -> None:
    give_tier(world, "act")
    publish_pleasing(world.engine, world.embedder)
    ask_for_help(world)
    world.chat_model.script_formulation_at_once(at_once_answer(knowledge=9))
    world.clock.advance(timedelta(minutes=1))
    world.chat_model.script_casual_planner(
        json.dumps({"need": "Just chatting", "act_ask": act_ask(understand="now")})
    )

    told = reply_instructions(world.client, world.chat_model, "now please")

    assert NONE_FITS in told
    assert formulations(world) == []


def test_another_time_saturday_morning_stores_a_follow_up_that_is_sent(
    world: World, chat_channel: FakeChatChannel
) -> None:
    onboard(world)
    give_tier(world, "act")
    ask_for_help(world)
    send(
        world.client,
        world.chat_model,
        world.clock,
        "another time, saturday morning?",
        act_ask=act_ask(understand="another_time"),
    )
    [journey] = rows(world, "SELECT * FROM journeys")
    [observation] = observations(world)
    assert (journey["stage"], journey["formulation_id"]) == ("understand", None)
    assert journey["observation_id"] == observation["id"]
    [step] = rows(world, "SELECT * FROM journey_steps WHERE status <> 'skipped'")
    assert (step["step"], step["status"]) == ("explore", "in_progress")
    assert ABOUT in step["goal"]
    saturday = singapore(12, 9)

    end_now(
        world,
        {
            "item": 1,
            "answer": "time",
            "time": saturday.astimezone(SINGAPORE).strftime("%Y-%m-%d %H:%M"),
            "outcome": None,
        },
    )

    [step] = rows(world, "SELECT * FROM journey_steps WHERE status <> 'skipped'")
    assert step["scheduled_at"] == saturday
    chat_channel.sent.clear()
    move_clock_to(world, saturday)
    world.scheduler.tick()
    assert DEFAULT_FOLLOW_UP_MESSAGE in sent_texts(chat_channel)
    [call] = world.chat_model.journey_follow_up_calls
    assert ABOUT in call.history[0].text
    assert formulations(world) == []


def test_saying_yes_to_the_follow_up_makes_the_formulation_from_the_kept_words(
    world: World, chat_channel: FakeChatChannel
) -> None:
    test_another_time_saturday_morning_stores_a_follow_up_that_is_sent(
        world, chat_channel
    )
    publish_pleasing(world.engine, world.embedder)
    world.chat_model.script_formulation_at_once(at_once_answer())
    world.clock.advance(timedelta(minutes=5))
    world.chat_model.script_casual_planner(
        json.dumps(
            {
                "need": "Just chatting",
                "journey_step": {"number": 1, "raised_by_user": False},
                "act_ask": act_ask(understand="now", quote=""),
            }
        )
    )

    told = reply_instructions(world.client, world.chat_model, "yes, let's do it")

    [observation] = observations(world)
    [formulation] = formulations(world)
    assert formulation["observation_id"] == observation["id"]
    assert formulation["status"] == "exploring"
    assert AT_ONCE_HYPOTHESIS in told
    [journey] = rows(world, "SELECT * FROM journeys WHERE formulation_id IS NULL")
    assert journey["status"] == "ended"
    [step] = rows(
        world,
        "SELECT * FROM journey_steps WHERE status <> 'skipped' "
        f"AND journey_id = '{journey['id']}'",
    )
    assert (step["step"], step["status"]) == ("explore", "reached")
    [understand] = rows(
        world, "SELECT * FROM journeys WHERE formulation_id IS NOT NULL"
    )
    assert (understand["stage"], understand["formulation_id"]) == (
        "understand",
        formulation["id"],
    )
    steps = rows(
        world,
        "SELECT step, status FROM journey_steps "
        f"WHERE journey_id = '{understand['id']}' ORDER BY position",
    )
    assert [(row["step"], row["status"]) for row in steps] == [
        ("explore", "reached"),
        ("share", "reached"),
        ("validate", "pending"),
        ("recognise", "pending"),
    ]


def test_practices_now_starts_an_act_journey_at_pick_a_practice(
    world: World,
) -> None:
    give_tier(world, "act")
    ask_for_help(world)
    world.clock.advance(timedelta(minutes=1))
    world.chat_model.script_casual_planner(
        json.dumps({"need": "Just chatting", "act_ask": act_ask(practices_now=True)})
    )

    told = reply_instructions(world.client, world.chat_model, "just practices please")

    assert PRACTICES_NOW in told
    [journey] = rows(world, "SELECT * FROM journeys")
    assert (journey["stage"], journey["status"], journey["formulation_id"]) == (
        "act",
        "active",
        None,
    )
    steps = {
        row["step"]: row["status"] for row in rows(world, "SELECT * FROM journey_steps")
    }
    assert steps["choose_a_change"] == "skipped"
    assert steps["pick_a_practice"] == "in_progress"
    assert formulations(world) == []
    [change_plan] = rows(world, "SELECT * FROM change_plans")
    assert (change_plan["goal"], change_plan["journey_id"]) == (QUOTE, journey["id"])


def test_with_open_theories_hearing_one_shares_it_now(world: World) -> None:
    give_tier(world, "act")
    formulation_id = seed_formulation(
        world.engine, world.clock, publish_pleasing(world.engine, world.embedder)
    )

    shown = casual_planner_sees(world.client, world.chat_model, ASK)

    assert OPEN_FORMULATIONS_LINE in shown
    assert f"{THEORIES_HEADER}\n[1] {PLEASING_HYPOTHESIS}" in shown
    world.clock.advance(timedelta(minutes=1))
    world.chat_model.script_casual_planner(
        json.dumps(
            {
                "need": "Just chatting",
                "act_ask": act_ask(case="open_formulations", theory=1),
            }
        )
    )

    told = reply_instructions(world.client, world.chat_model, "yes tell me")

    assert "They asked to hear your theory" in told
    assert PLEASING_HYPOTHESIS in told
    [formulation] = formulations(world)
    assert formulation["id"] == formulation_id
    assert formulation["status"] == "exploring"
    assert formulation["shared_at"] is not None


def test_a_yes_to_the_follow_up_that_fails_keeps_the_understand_journey(
    world: World, chat_channel: FakeChatChannel
) -> None:
    test_another_time_saturday_morning_stores_a_follow_up_that_is_sent(
        world, chat_channel
    )
    world.chat_model.script_formulation_at_once("sorry", "still sorry")
    world.clock.advance(timedelta(minutes=5))
    world.chat_model.script_casual_planner(
        json.dumps(
            {
                "need": "Just chatting",
                "journey_step": {"number": 1, "raised_by_user": False},
                "act_ask": act_ask(understand="now", quote=""),
            }
        )
    )

    told = reply_instructions(world.client, world.chat_model, "yes, let's do it")

    assert "you couldn't put a possible reason together" in told
    assert formulations(world) == []
    [journey] = rows(world, "SELECT * FROM journeys")
    assert journey["status"] == "active"


def test_another_time_said_twice_makes_one_understand_journey(world: World) -> None:
    give_tier(world, "act")
    ask_for_help(world)
    for message in ("another time", "yeah another day, not now"):
        send(
            world.client,
            world.chat_model,
            world.clock,
            message,
            act_ask=act_ask(understand="another_time"),
        )

    assert len(rows(world, "SELECT * FROM journeys")) == 1
    assert len(observations(world)) == 1


def test_another_time_with_a_quote_not_in_their_texts_keeps_nothing(
    world: World,
) -> None:
    give_tier(world, "act")
    ask_for_help(world)

    send(
        world.client,
        world.chat_model,
        world.clock,
        "another time",
        act_ask=act_ask(understand="another_time", quote="never said this"),
    )

    assert rows(world, "SELECT * FROM journeys") == []
    assert observations(world) == []


def test_words_kept_at_once_count_as_this_conversations_never_earlier(
    world: World,
) -> None:
    give_tier(world, "act")
    publish_pleasing(world.engine, world.embedder)
    ask_for_help(world)
    world.chat_model.script_formulation_at_once(at_once_answer())
    send(
        world.client,
        world.chat_model,
        world.clock,
        "let's look at why now",
        act_ask=act_ask(understand="now"),
    )

    end_now(world)

    [call] = world.chat_model.pattern_calls
    shown = call.history[0].text
    new_part, earlier_part = shown.split("Earlier Observations closest in meaning:")
    assert f'Their words: "{QUOTE}"' in new_part
    assert QUOTE not in earlier_part


def test_the_next_casual_planner_sees_the_choice_it_offered(world: World) -> None:
    give_tier(world, "act")
    ask_for_help(world)
    world.clock.advance(timedelta(minutes=1))

    shown = casual_planner_sees(world.client, world.chat_model, "hmm, now I think")

    assert (
        f"Direct ask for help (no_formulation) about: {ABOUT} Offered them the "
        "choice; nothing chosen yet."
    ) in shown


def test_home_shows_an_understand_journey_with_what_they_asked_help_with(
    world: World,
) -> None:
    give_tier(world, "act")
    ask_for_help(world)
    send(
        world.client,
        world.chat_model,
        world.clock,
        "another time",
        act_ask=act_ask(understand="another_time"),
    )

    shown = home(world)

    [journey] = rows(world, "SELECT id FROM journeys")
    assert shown["journeys"] == [
        {
            "id": str(journey["id"]),
            "stage": "understand",
            "next_step": "explore",
            "hypothesis": ABOUT,
        }
    ]
