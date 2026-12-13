import json
from datetime import timedelta
from typing import Any

from companion.core.act_ask import (
    NONE_FITS,
    PRACTICES_NOW,
    THEORIES_HEADER,
)
from companion.core.act_planner import DIRECT_ASK_AIM
from companion.core.conversation_director import DIRECT_ASK_OPTION
from companion.core.formulation_reactions import MADE_AT_ONCE_NOTE
from tests.fakes import (
    DEFAULT_FOLLOW_UP_MESSAGE,
    FakeChatChannel,
    direct_ask_plan_answer,
    director_answer,
    understanding_answer,
)
from tests.knowledge_base_helpers import add_knowledge, knowledge_version
from tests.telegram_helpers import send_to_webhook, telegram_text_update
from tests.test_curiosities import casual_planner_sees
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
PRACTICE_NAME = "Saying no kindly"


def act_ask(**chosen: Any) -> dict[str, Any]:
    """An `act_ask` the Act Stage Planner writes about saying yes to everyone."""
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
            PRACTICE_NAME,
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


def on_direct_ask(
    world: World,
    message: str,
    asked: dict[str, Any] | None,
    journey: int | None = None,
    knowledge: tuple[int, ...] = (),
) -> str:
    """Send a message the Director puts on the Direct ask, a minute later.

    Args:
        world: The app's fakes.
        message: Their text.
        asked: The `act_ask` the Act Stage Planner writes; None for none.
        journey: The "another time" Journey's number the Director picks;
            None for a new ask.
        knowledge: The practice numbers the planner picks.

    Returns:
        What the Act Stage Planner was shown; "" when it wasn't called.
    """
    world.clock.advance(timedelta(minutes=1))
    calls = world.chat_model.act_stage_planner_calls
    before = len(calls)
    world.chat_model.script_director(
        director_answer("act", journey, "They asked for help.", direct_ask=True)
    )
    world.chat_model.script_act_stage_planner(
        direct_ask_plan_answer(asked, knowledge=knowledge)
    )
    world.chat_model.script("mm, sure")
    send_to_webhook(world.client, telegram_text_update(message))
    return calls[-1].history[0].text if len(calls) > before else ""


def next_message(world: World, message: str = "ok, go on") -> None:
    """Send the next message, with no Director answer scripted."""
    world.clock.advance(timedelta(minutes=1))
    world.chat_model.script("mm")
    send_to_webhook(world.client, telegram_text_update(message))


def reply_told(world: World) -> str:
    """What the latest reply on a Direct ask was told."""
    return next(
        call.instructions
        for call in reversed(world.chat_model.calls)
        if DIRECT_ASK_AIM in call.instructions
    )


def ask_for_help(world: World) -> str:
    """The Act User asks for help; the reply offers the choice.

    Returns:
        What the Act Stage Planner was shown.
    """
    return on_direct_ask(world, ASK, act_ask())


def directions(world: World) -> list[dict[str, Any]]:
    """Every Direction record, oldest first."""
    return rows(world, "SELECT * FROM directions ORDER BY position")


def formulations(world: World) -> list[dict[str, Any]]:
    """Every stored Formulation."""
    return rows(world, "SELECT * FROM formulations")


def observations(world: World) -> list[dict[str, Any]]:
    """Every stored Observation."""
    return rows(world, "SELECT * FROM observations")


def test_an_act_users_ask_is_planned_by_the_act_planner_with_the_lines(
    world: World,
) -> None:
    give_tier(world, "act")

    shown = ask_for_help(world)

    assert DIRECT_ASK_OPTION in world.chat_model.director_calls[-1].history[0].text
    assert "This reply is on their Direct ask for help." in shown
    assert "If they ask you for help with something themselves" in shown
    assert NO_FORMULATION_LINE in shown
    assert OPEN_FORMULATIONS_LINE not in shown
    assert "Curiosit" not in shown
    assert world.chat_model.casual_planner_calls == []
    [record] = directions(world)
    assert (record["direction"], record["direct_ask"], record["journey_id"]) == (
        "act",
        True,
        None,
    )
    [kept] = rows(world, "SELECT * FROM direct_asks")
    assert kept["act_ask"]["about"] == ABOUT
    assert kept["next_direction"] is None


def test_an_understand_user_gets_no_offer(world: World) -> None:
    give_tier(world, "understand")

    shown = casual_planner_sees(world.client, world.chat_model, ASK)

    assert world.chat_model.director_calls == []
    assert world.chat_model.act_stage_planner_calls == []
    assert "If they ask you for help with something themselves" not in shown
    assert NO_FORMULATION_LINE not in shown
    assert rows(world, "SELECT * FROM direct_asks") == []


def test_an_overwhelmed_act_user_gets_no_offer(world: World) -> None:
    give_tier(world, "act")
    world.chat_model.script_understanding(understanding_answer(distress="overwhelmed"))

    shown = casual_planner_sees(world.client, world.chat_model, ASK)

    assert world.chat_model.director_calls == []
    assert world.chat_model.act_stage_planner_calls == []
    assert NO_FORMULATION_LINE not in shown


def test_the_casual_planners_call_no_longer_shows_direct_ask_lines(
    world: World,
) -> None:
    give_tier(world, "act")
    world.chat_model.script_director(director_answer())

    shown = casual_planner_sees(world.client, world.chat_model, "how was your day")

    assert len(world.chat_model.director_calls) == 1
    assert "If they ask you for help with something themselves" not in shown
    assert NO_FORMULATION_LINE not in shown
    assert '"act_ask"' not in world.chat_model.casual_planner_calls[-1].instructions


def test_the_first_ask_offers_the_choice_in_the_spirit_of_the_lines(
    world: World,
) -> None:
    give_tier(world, "act")

    ask_for_help(world)

    told = reply_told(world)
    assert f"They asked you for help with this: {ABOUT}" in told
    assert "ask whether they'd also like to look at why it happens first" in told
    assert NO_FORMULATION_LINE in told
    assert world.chat_model.formulation_at_once_calls == []
    assert formulations(world) == observations(world) == []


def test_look_at_why_now_makes_a_formulation_then_understand_comes_next(
    world: World,
) -> None:
    give_tier(world, "act")
    pleasing = publish_pleasing(world.engine, world.embedder)
    publish_practice(world)
    ask_for_help(world)
    world.chat_model.script_formulation_at_once(at_once_answer())

    on_direct_ask(world, "let's look at why now", act_ask(understand="now"))

    told = reply_told(world)
    [call] = world.chat_model.formulation_at_once_calls
    shown = call.history[0].text
    assert "People-pleasing" in shown
    assert PRACTICE_NAME not in shown
    assert f'Their words: "{QUOTE}"' in shown
    [observation] = observations(world)
    [asked] = rows(
        world, f"SELECT * FROM conversation_messages WHERE content = '{ASK}'"
    )
    assert observation["source_excerpt"] == QUOTE
    assert observation["message_id"] == asked["id"]
    assert (observation["description"], observation["type"]) == (ABOUT, "behaviour")
    [formulation] = formulations(world)
    assert formulation["pattern_id"] is None
    assert formulation["observation_id"] == observation["id"]
    assert formulation["knowledge_version_id"] == pleasing
    assert formulation["status"] == "exploring"
    assert formulation["shared_at"] is not None
    [evidence] = rows(world, "SELECT * FROM formulation_evidence")
    assert (evidence["observation_id"], evidence["stance"]) == (
        observation["id"],
        "supports",
    )
    assert AT_ONCE_HYPOTHESIS in told
    assert "Tell them this possible reason now" in told
    [journey] = rows(world, "SELECT * FROM journeys")
    kept = rows(world, "SELECT * FROM direct_asks ORDER BY position")[-1]
    assert (kept["next_direction"], kept["next_journey_id"]) == (
        "understand",
        journey["id"],
    )

    world.chat_model.script_understand_stage_planner()
    next_message(world, "hm, maybe")

    latest = directions(world)[-1]
    assert (latest["direction"], latest["journey_id"]) == ("understand", journey["id"])
    assert latest["asked_director"] is False
    assert "They chose on their Direct ask" in latest["reason"]
    assert len(world.chat_model.director_calls) == 2
    assert len(world.chat_model.understand_stage_planner_calls) == 1


def test_this_is_me_before_it_was_told_is_not_read_as_recognised(
    world: World,
) -> None:
    give_tier(world, "act")
    publish_pleasing(world.engine, world.embedder)
    ask_for_help(world)
    world.chat_model.script_formulation_at_once(at_once_answer())
    on_direct_ask(
        world, "yes that's me, let's look at why now", act_ask(understand="now")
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
    on_direct_ask(world, "let's look at why now", act_ask(understand="now"))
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

    on_direct_ask(world, "now please", act_ask(understand="now"))

    assert NONE_FITS in reply_told(world)
    assert formulations(world) == []
    assert len(observations(world)) == 1


def test_a_link_to_knowledge_not_shown_is_refused(world: World) -> None:
    give_tier(world, "act")
    publish_pleasing(world.engine, world.embedder)
    ask_for_help(world)
    world.chat_model.script_formulation_at_once(at_once_answer(knowledge=9))

    on_direct_ask(world, "now please", act_ask(understand="now"))

    assert NONE_FITS in reply_told(world)
    assert formulations(world) == []


def another_time_saturday(world: World, chat_channel: FakeChatChannel) -> None:
    """Ask for help, choose another time, then agree Saturday morning."""
    onboard(world)
    give_tier(world, "act")
    ask_for_help(world)
    on_direct_ask(
        world, "another time, saturday morning?", act_ask(understand="another_time")
    )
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
    chat_channel.sent.clear()
    move_clock_to(world, saturday)
    world.scheduler.tick()


def test_another_time_keeps_a_follow_up_that_is_sent_and_casual_comes_next(
    world: World, chat_channel: FakeChatChannel
) -> None:
    onboard(world)
    give_tier(world, "act")
    ask_for_help(world)

    on_direct_ask(
        world, "another time, saturday morning?", act_ask(understand="another_time")
    )

    [journey] = rows(world, "SELECT * FROM journeys")
    [observation] = observations(world)
    assert (journey["stage"], journey["formulation_id"]) == ("understand", None)
    assert journey["observation_id"] == observation["id"]
    [step] = rows(world, "SELECT * FROM journey_steps WHERE status <> 'skipped'")
    assert (step["step"], step["status"]) == ("get_context", "in_progress")
    assert ABOUT in step["goal"]
    kept = rows(world, "SELECT * FROM direct_asks ORDER BY position")[-1]
    assert (kept["next_direction"], kept["next_journey_id"]) == ("casual", None)
    next_message(world, "cool, thanks")
    latest = directions(world)[-1]
    assert (latest["direction"], latest["asked_director"]) == ("casual", False)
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
    another_time_saturday(world, chat_channel)
    publish_pleasing(world.engine, world.embedder)
    world.chat_model.script_formulation_at_once(at_once_answer())
    world.clock.advance(timedelta(minutes=4))

    shown = on_direct_ask(
        world, "yes, let's do it", act_ask(understand="now", quote=""), journey=1
    )

    assert "chose to look at why another time" in shown
    assert f'"{QUOTE}"' in shown
    told = reply_told(world)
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
    assert (step["step"], step["status"]) == ("get_context", "reached")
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
        ("get_context", "reached"),
        ("share", "reached"),
        ("explore_together", "pending"),
        ("aware", "pending"),
    ]
    latest = directions(world)[-1]
    assert (latest["direction"], latest["direct_ask"], latest["journey_id"]) == (
        "act",
        True,
        journey["id"],
    )


def test_practices_now_starts_an_act_journey_and_pick_a_practice_comes_next(
    world: World,
) -> None:
    give_tier(world, "act")
    publish_practice(world)
    shown_first = ask_for_help(world)

    on_direct_ask(
        world, "just practices please", act_ask(practices_now=True), knowledge=(1,)
    )

    assert f"{PRACTICE_NAME} (practice" in shown_first
    told = reply_told(world)
    assert PRACTICES_NOW in told
    assert PRACTICE_NAME in told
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
    assert change_plan["goal_context"]["note"] == ABOUT
    assert any(line["text"] == ASK for line in change_plan["goal_context"]["exchange"])

    world.chat_model.script_act_stage_planner()
    next_message(world, "the first one sounds good")

    latest = directions(world)[-1]
    assert (latest["direction"], latest["journey_id"], latest["direct_ask"]) == (
        "act",
        journey["id"],
        False,
    )
    planned = world.chat_model.act_stage_planner_calls[-1].history[0].text
    assert "Act, step Pick a practice." in planned
    assert f'- Goal: "{QUOTE}"' in planned
    assert f"What it shows: {ABOUT}" in planned


def test_hearing_a_theory_tells_it_then_understand_comes_next(world: World) -> None:
    give_tier(world, "act")
    formulation_id = seed_formulation(
        world.engine, world.clock, publish_pleasing(world.engine, world.embedder)
    )
    shown = on_direct_ask(world, ASK, act_ask(case="open_formulations"))

    assert OPEN_FORMULATIONS_LINE in shown
    assert f"{THEORIES_HEADER}\n[1] {PLEASING_HYPOTHESIS}" in shown

    on_direct_ask(world, "yes tell me", act_ask(case="open_formulations", theory=1))

    told = reply_told(world)
    assert "They asked to hear your theory" in told
    assert PLEASING_HYPOTHESIS in told
    [formulation] = formulations(world)
    assert formulation["id"] == formulation_id
    assert formulation["status"] == "exploring"
    assert formulation["shared_at"] is not None
    [journey] = rows(world, "SELECT * FROM journeys")
    assert journey["formulation_id"] == formulation_id
    steps = {
        row["step"]: row["status"]
        for row in rows(
            world,
            f"SELECT * FROM journey_steps WHERE journey_id = '{journey['id']}'",
        )
    }
    assert (steps["get_context"], steps["share"], steps["explore_together"]) == (
        "reached",
        "reached",
        "pending",
    )
    [share] = rows(
        world,
        "SELECT * FROM journey_steps WHERE step = 'share' "
        f"AND journey_id = '{journey['id']}'",
    )
    assert share["outcome"] == "yes tell me"
    assert share["outcome_context"]["note"] == "They asked to hear Zeph's theory."
    world.chat_model.script_understand_stage_planner()
    next_message(world, "huh, interesting")
    latest = directions(world)[-1]
    assert (latest["direction"], latest["journey_id"]) == ("understand", journey["id"])
    assert latest["asked_director"] is False


def test_a_yes_to_the_follow_up_that_fails_keeps_the_understand_journey(
    world: World, chat_channel: FakeChatChannel
) -> None:
    another_time_saturday(world, chat_channel)
    world.chat_model.script_formulation_at_once("sorry", "still sorry")
    world.clock.advance(timedelta(minutes=4))

    on_direct_ask(
        world, "yes, let's do it", act_ask(understand="now", quote=""), journey=1
    )

    assert "you couldn't put a possible reason together" in reply_told(world)
    assert formulations(world) == []
    [journey] = rows(world, "SELECT * FROM journeys")
    assert journey["status"] == "active"


def test_another_time_said_twice_makes_one_understand_journey(world: World) -> None:
    give_tier(world, "act")
    ask_for_help(world)
    on_direct_ask(world, "another time", act_ask(understand="another_time"))
    next_message(world, "thanks")

    on_direct_ask(
        world, "yeah another day, not now", act_ask(understand="another_time")
    )

    assert len(rows(world, "SELECT * FROM journeys")) == 1
    assert len(observations(world)) == 1


def test_another_time_with_a_quote_not_in_their_texts_keeps_nothing(
    world: World,
) -> None:
    give_tier(world, "act")
    ask_for_help(world)

    on_direct_ask(
        world,
        "another time",
        act_ask(understand="another_time", quote="never said this"),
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
    on_direct_ask(world, "let's look at why now", act_ask(understand="now"))

    end_now(world)

    [call] = world.chat_model.pattern_calls
    shown = call.history[0].text
    new_part, earlier_part = shown.split("Earlier Observations closest in meaning:")
    assert f'Their words: "{QUOTE}"' in new_part
    assert QUOTE not in earlier_part


def test_the_next_act_planner_call_sees_the_choice_it_offered(world: World) -> None:
    give_tier(world, "act")
    ask_for_help(world)

    shown = on_direct_ask(world, "hmm, now I think", None)

    assert (
        f"Direct ask for help (no_formulation) about: {ABOUT} Offered them the "
        "choice; nothing chosen yet."
    ) in shown


def test_home_shows_an_understand_journey_with_what_they_asked_help_with(
    world: World,
) -> None:
    give_tier(world, "act")
    ask_for_help(world)
    on_direct_ask(world, "another time", act_ask(understand="another_time"))

    shown = home(world)

    [journey] = rows(world, "SELECT id FROM journeys")
    assert shown["journeys"] == [
        {
            "id": str(journey["id"]),
            "stage": "understand",
            "next_step": "get_context",
            "hypothesis": ABOUT,
        }
    ]


def test_practices_now_with_none_picked_gets_the_practices_found_for_the_topic(
    world: World,
) -> None:
    give_tier(world, "act")
    publish_practice(world)
    ask_for_help(world)

    shown = on_direct_ask(
        world, "just the practices for now please", act_ask(practices_now=True)
    )

    assert f"[1] {PRACTICE_NAME} (practice" in shown
    assert PRACTICE_NAME in reply_told(world)
