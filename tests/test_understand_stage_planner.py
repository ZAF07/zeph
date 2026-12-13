from datetime import timedelta
from typing import Any
from uuid import UUID

from companion.adapters.postgres.repositories import build_postgres_repositories
from companion.core.journey_rules import STEP_GOALS, understand_journey_for
from companion.core.models import (
    Journey,
    JourneyStatus,
    JourneyStepName,
    JourneyStepStatus,
)
from companion.core.stage_planner import FALLBACK_AIM
from companion.core.understand_planner import (
    ASK_TO_SHARE_NOTE,
    GET_CONTEXT_NOTE,
    JUST_REVISED_NOTE,
)
from tests.fakes import (
    FakeChatChannel,
    director_answer,
    journey_check_answer,
    stage_plan_answer,
)
from tests.knowledge_base_helpers import (
    add_knowledge,
    fit_check_picks,
    knowledge_version,
)
from tests.telegram_helpers import send_to_webhook, telegram_text_update
from tests.test_curiosities import end_conversation, end_current_conversation
from tests.test_curiosity_pace_in_replies import send
from tests.test_formulation_sharing import (
    MISSING_EVIDENCE,
    PLEASING_HYPOTHESIS,
    formulation_curiosities,
    publish_pleasing,
    seed_formulation,
    stored_formulation,
    the_user_id,
)
from tests.test_formulations import formulation_answer, proposed
from tests.test_journeys import World, end_now, rows, world
from tests.test_learning_aim import MONEY_AIM

__all__ = ["world"]

PLAIN_NAME = "saying yes to everyone"
YES = "ok go on, tell me"
FITS = "like last week when my manager asked me to cover the weekend"
NOT_QUITE = "it's not that I want them pleased, I just hate the fight after"
NOT_ME = "no, honestly that isn't me at all"
REVISED_HYPOTHESIS = (
    "They may say yes to avoid the argument a refusal would start, more than "
    "to keep others pleased."
)


def understand_journey(
    world: World, status: str = "hypothesised", supporting: int = 1, **columns: Any
) -> tuple[UUID, UUID]:
    """Store a Formulation with its Understand Journey, as code makes it.

    Returns:
        The Formulation's ID and its Journey's ID.
    """
    formulation_id = seed_formulation(
        world.engine,
        world.clock,
        publish_pleasing(world.engine, world.embedder),
        status=status,
        supporting=supporting,
        plain_name=PLAIN_NAME,
        **columns,
    )
    repositories = build_postgres_repositories(world.engine)
    [formulation] = repositories.formulations.list_for_user(the_user_id(world.engine))
    journey = understand_journey_for(formulation, world.clock.now())
    assert journey is not None
    repositories.journeys.save(journey)
    return formulation_id, journey.id


def at_explore_together(world: World, supporting: int = 3) -> tuple[UUID, UUID]:
    """Store a shared Formulation whose Understand Journey is at Explore it together."""
    return understand_journey(
        world,
        status="exploring",
        supporting=supporting,
        shared_at=world.clock.now() - timedelta(days=2),
    )


def stored_journey(world: World, journey_id: UUID) -> Journey:
    """Read a Journey as stored."""
    journeys = build_postgres_repositories(world.engine).journeys.list_for_user(
        the_user_id(world.engine)
    )
    return next(journey for journey in journeys if journey.id == journey_id)


def step_status(journey: Journey, name: JourneyStepName) -> JourneyStepStatus:
    """The status of one of a Journey's steps."""
    return next(step.status for step in journey.steps if step.step == name)


def say(
    world: World,
    message: str,
    plan: str,
    check: str | None = None,
    director: str = director_answer("understand", 1, "They raised it."),
) -> None:
    """Send a message on the Understand Journey, a minute after the last.

    The Journey check answers `check`, or says nothing changes.
    """
    world.clock.advance(timedelta(minutes=1))
    world.chat_model.script_director(director)
    world.chat_model.script_journey_check(check or journey_check_answer())
    world.chat_model.script_understand_stage_planner(plan)
    world.chat_model.script("mm, tell me more")
    send_to_webhook(world.client, telegram_text_update(message))


def latest_turn(world: World) -> list[str]:
    """The model calls since the latest Director call, in order."""
    order = world.chat_model.call_order
    last_director = len(order) - 1 - order[::-1].index("conversation_director")
    return order[last_director:]


def planner_sees(world: World) -> str:
    """What the latest Understand Stage Planner call was given."""
    return world.chat_model.understand_stage_planner_calls[-1].history[0].text


def reply_told(world: World) -> str:
    """What the latest reply call was told."""
    return world.chat_model.calls[-1].instructions


def plan_with_prose_first(step_aim: str) -> str:
    """A Stage Plan answer, as the planner gives it with prose before the JSON."""
    return f"Thinking it through first.\n{stage_plan_answer(step_aim)}"


def offered_moves(world: World) -> list[str]:
    """The Move names the latest Understand Stage Planner call was offered."""
    section = planner_sees(world).split("Moves you may make:\n")[1].split("\n\n")[0]
    return [line[2:].split(":")[0] for line in section.splitlines()]


def planner_told(world: World) -> str:
    """The instructions the latest Understand Stage Planner call was given."""
    return world.chat_model.understand_stage_planner_calls[-1].instructions


def test_the_director_picks_understand_and_the_planner_sees_only_its_stage(
    world: World,
) -> None:
    add_knowledge(
        world.engine,
        world.embedder,
        knowledge_version(
            "Weekend guilt",
            "Saying yes to the manager about the weekend.",
            type="concept",
        ),
    )
    add_knowledge(
        world.engine,
        world.embedder,
        knowledge_version(
            "Fear of conflict",
            "Saying yes to the manager about the weekend to avoid a fight.",
            type="mechanism",
        ),
    )
    _, journey_id = understand_journey(world, scope="their manager, not their team")
    send(
        world.client,
        world.chat_model,
        world.clock,
        "money is tight this month",
        learning_aim={**MONEY_AIM},
    )
    world.chat_model.script_knowledge_fit_check(
        fit_check_picks(world.engine, "Fear of conflict")
    )

    say(
        world,
        "my manager asked about the weekend and I said yes again",
        stage_plan_answer("Ask what went through their mind before saying yes."),
    )

    turn = latest_turn(world)
    assert (
        turn.index("conversation_director")
        < turn.index("journey_check")
        < turn.index("knowledge_fit_check")
        < turn.index("understand_stage_planner")
        < turn.index("reply")
    )
    assert "casual_planner" not in turn
    assert "step_check" not in turn
    checked = world.chat_model.journey_check_calls[-1].history[0].text
    assert "The state: Understand, Get context." in checked
    assert world.seeded_settings["exit_criteria_get_context"] in checked
    assert PLEASING_HYPOTHESIS in checked
    shown = planner_sees(world)
    assert f'This Journey: "{PLAIN_NAME}", Understand, state Get context.' in shown
    assert STEP_GOALS[JourneyStepName.GET_CONTEXT] in shown
    assert world.seeded_settings["exit_criteria_get_context"] in shown
    assert PLEASING_HYPOTHESIS in shown
    assert "Where in their life: their manager, not their team" in shown
    assert MISSING_EVIDENCE in shown
    assert "Fear of conflict (mechanism, knowledge version " in shown
    assert "Weekend guilt" not in shown
    assert MONEY_AIM["aim"] not in shown
    assert "Curiosit" not in shown
    assert "Learning Aim" not in shown
    told = reply_told(world)
    assert "Ask what went through their mind before saying yes." in told
    assert GET_CONTEXT_NOTE in told
    assert PLEASING_HYPOTHESIS not in told
    [plan] = rows(world, "SELECT * FROM stage_plans")
    assert plan["journey_id"] == journey_id
    assert plan["step"] == "get_context"
    assert step_status(
        stored_journey(world, journey_id), JourneyStepName.GET_CONTEXT
    ) == (JourneyStepStatus.IN_PROGRESS)
    steps = [
        row["step"]
        for row in rows(world, "SELECT step FROM model_calls ORDER BY position")
    ]
    assert steps.index("journey_check") < steps.index("understand_stage_planner")


def test_the_check_moves_each_state_before_planning_and_share_waits_for_the_send(
    world: World, chat_channel: FakeChatChannel
) -> None:
    formulation_id, journey_id = understand_journey(world, supporting=1)

    say(
        world,
        "my manager asked me to cover the weekend again",
        stage_plan_answer(
            "Note the yes comes before he finishes.", lead_move="Observe"
        ),
    )

    assert offered_moves(world) == ["Reframe", "Get curious", "Observe", "Explain"]

    say(
        world,
        "he always asks on a Friday, when it's too late to say no",
        stage_plan_answer(
            "Ask whether they want to hear Zeph's theory.", lead_move="Synthesise"
        ),
        journey_check_answer("to_share", None, "knows it's about work"),
    )

    assert offered_moves(world) == ["Synthesise"]
    told = reply_told(world)
    assert ASK_TO_SHARE_NOTE in told
    assert PLEASING_HYPOTHESIS not in told
    journey = stored_journey(world, journey_id)
    assert step_status(journey, JourneyStepName.GET_CONTEXT) == (
        JourneyStepStatus.REACHED
    )
    assert step_status(journey, JourneyStepName.SHARE) == JourneyStepStatus.IN_PROGRESS
    assert stored_formulation(world.engine, formulation_id)["status"] == "hypothesised"

    chat_channel.text_send_failures.append(RuntimeError("Telegram is down"))
    say(
        world,
        YES,
        stage_plan_answer(
            "Share the possible reason as a possibility.", lead_move="Synthesise"
        ),
        journey_check_answer("shared", YES, "said yes to hearing it"),
    )

    assert PLEASING_HYPOTHESIS in reply_told(world)
    unsent = stored_journey(world, journey_id)
    assert step_status(unsent, JourneyStepName.SHARE) == JourneyStepStatus.IN_PROGRESS
    assert stored_formulation(world.engine, formulation_id)["status"] == "hypothesised"

    say(
        world,
        YES,
        stage_plan_answer(
            "Share the possible reason as a possibility.", lead_move="Synthesise"
        ),
        journey_check_answer("shared", YES, "said yes to hearing it"),
    )

    assert PLEASING_HYPOTHESIS in reply_told(world)
    journey = stored_journey(world, journey_id)
    share = next(step for step in journey.steps if step.step == JourneyStepName.SHARE)
    assert (share.status, share.outcome) == (JourneyStepStatus.REACHED, YES)
    assert share.outcome_context is not None
    assert share.outcome_context.note == "said yes to hearing it"
    shared = stored_formulation(world.engine, formulation_id)
    assert (shared["status"], shared["shared_at"]) == ("exploring", world.clock.now())
    plans = rows(world, "SELECT form FROM stage_plans ORDER BY made_at")
    assert plans[-1]["form"]["shares_reason"] is True

    say(world, FITS, stage_plan_answer("Explain why the yes comes so fast."))

    assert "state Explore it together" in planner_sees(world)
    assert offered_moves(world) == [
        "Reframe",
        "Get curious",
        "Observe",
        "Synthesise",
        "Explain",
        "Challenge",
    ]
    assert PLEASING_HYPOTHESIS in reply_told(world)
    assert world.chat_model.step_check_calls == []


def test_no_step_check_call_is_made_on_an_understand_turn_even_when_flagged(
    world: World,
) -> None:
    _, journey_id = at_explore_together(world)

    say(world, FITS, stage_plan_answer("Ask for a moment it happened.", True))

    assert "step_check" not in latest_turn(world)
    [plan] = rows(world, "SELECT form FROM stage_plans")
    assert plan["form"]["check_step_exit"] is False
    journey = stored_journey(world, journey_id)
    assert step_status(journey, JourneyStepName.EXPLORE_TOGETHER) == (
        JourneyStepStatus.IN_PROGRESS
    )


def test_a_quote_not_in_their_messages_is_refused(world: World) -> None:
    formulation_id, journey_id = at_explore_together(world)

    say(
        world,
        "hmm maybe",
        stage_plan_answer("Ask for a moment it happened."),
        journey_check_answer("aware", "I always say yes to everyone", "made up"),
    )

    assert "state Explore it together" in planner_sees(world)
    journey = stored_journey(world, journey_id)
    assert step_status(journey, JourneyStepName.EXPLORE_TOGETHER) == (
        JourneyStepStatus.IN_PROGRESS
    )
    assert stored_formulation(world.engine, formulation_id)["status"] == "exploring"


def test_rejected_sets_it_aside_and_ends_the_journey(world: World) -> None:
    formulation_id, journey_id = at_explore_together(world)

    say(
        world,
        NOT_ME,
        stage_plan_answer("Check whether any of it fits."),
        journey_check_answer("rejected", NOT_ME, "says it isn't them"),
    )

    assert "understand_stage_planner" not in latest_turn(world)
    ended = stored_journey(world, journey_id)
    assert ended.status == JourneyStatus.ENDED
    validate = next(
        s for s in ended.steps if s.step == JourneyStepName.EXPLORE_TOGETHER
    )
    assert validate.outcome == NOT_ME
    assert validate.outcome_context is not None
    rejected = stored_formulation(world.engine, formulation_id)
    assert rejected["status"] == "set_aside"
    assert rejected["rejected_at"] is not None


def test_revised_with_the_same_knowledge_rewrites_it_and_stays_in_explore_together(
    world: World,
) -> None:
    formulation_id, journey_id = at_explore_together(world)
    world.chat_model.script_formulations(
        formulation_answer(
            proposed(
                knowledge=1,
                hypothesis=REVISED_HYPOTHESIS,
                evidence={1: "contradicts", 2: "supports", 3: "supports"},
            )
        )
    )

    say(
        world,
        NOT_QUITE,
        stage_plan_answer("Say which part didn't fit."),
        journey_check_answer("revised", NOT_QUITE, "the fight, not pleasing them"),
    )

    stances = [
        row["stance"]
        for row in rows(
            world,
            "SELECT stance FROM formulation_evidence "
            f"WHERE formulation_id = '{formulation_id}' ORDER BY stance",
        )
    ]
    assert stances == ["contradicts", "supports", "supports"]
    shown = world.chat_model.formulation_calls[-1].history[0].text
    assert "They said this possible reason doesn't fit as it stands." in shown
    assert f'"{NOT_QUITE}"' in shown
    revised = stored_formulation(world.engine, formulation_id)
    assert revised["hypothesis"] == REVISED_HYPOTHESIS
    assert revised["status"] == "exploring"
    assert revised["shared_at"] is not None
    assert revised["revised_at"] is not None
    journey = stored_journey(world, journey_id)
    assert journey.status == JourneyStatus.ACTIVE
    assert step_status(journey, JourneyStepName.GET_CONTEXT) == (
        JourneyStepStatus.REACHED
    )
    assert step_status(journey, JourneyStepName.SHARE) == JourneyStepStatus.REACHED
    assert step_status(journey, JourneyStepName.EXPLORE_TOGETHER) == (
        JourneyStepStatus.IN_PROGRESS
    )
    assert f'Just revised: what didn\'t fit, in their words: "{NOT_QUITE}"' in (
        planner_sees(world)
    )
    told = reply_told(world)
    assert JUST_REVISED_NOTE in told
    assert REVISED_HYPOTHESIS in told

    say(world, "so what now", stage_plan_answer("Explain the fight part."))

    assert "Just revised" not in planner_sees(world)
    assert JUST_REVISED_NOTE not in reply_told(world)


def test_revised_with_other_knowledge_makes_a_new_one_and_sets_the_old_aside(
    world: World,
) -> None:
    formulation_id, journey_id = at_explore_together(world)
    add_knowledge(
        world.engine,
        world.embedder,
        knowledge_version(
            "Conflict avoidance",
            "Giving in to stop an argument before it starts.",
            type="mechanism",
        ),
    )
    world.chat_model.script_formulations(
        formulation_answer(proposed(knowledge=2, hypothesis=REVISED_HYPOTHESIS))
    )

    say(
        world,
        NOT_QUITE,
        stage_plan_answer("Say which part didn't fit."),
        journey_check_answer("revised", NOT_QUITE, "the fight, not pleasing them"),
    )

    old = stored_formulation(world.engine, formulation_id)
    assert old["status"] == "set_aside"
    assert old["set_aside_revised_at"] is not None
    assert old["rejected_at"] is None
    assert stored_journey(world, journey_id).status == JourneyStatus.ENDED
    [new] = rows(world, f"SELECT * FROM formulations WHERE id != '{formulation_id}'")
    assert new["hypothesis"] == REVISED_HYPOTHESIS
    assert new["status"] == "exploring"
    assert new["revised_at"] is not None
    [new_journey] = [
        journey
        for journey in build_postgres_repositories(world.engine).journeys.list_for_user(
            the_user_id(world.engine)
        )
        if journey.formulation_id == new["id"]
    ]
    assert new_journey.status == JourneyStatus.ACTIVE
    assert step_status(new_journey, JourneyStepName.EXPLORE_TOGETHER) == (
        JourneyStepStatus.IN_PROGRESS
    )
    [plan] = rows(world, "SELECT * FROM stage_plans")
    assert plan["journey_id"] == new_journey.id
    assert f'"{NOT_QUITE}"' in planner_sees(world)
    assert JUST_REVISED_NOTE in reply_told(world)


def test_a_revise_in_an_earlier_conversation_is_not_named(world: World) -> None:
    at_explore_together(world)
    world.chat_model.script_formulations(
        formulation_answer(proposed(knowledge=1, hypothesis=REVISED_HYPOTHESIS))
    )
    say(
        world,
        NOT_QUITE,
        stage_plan_answer("Say which part didn't fit."),
        journey_check_answer("revised", NOT_QUITE, "the fight, not pleasing them"),
    )
    end_current_conversation(
        world.chat_model, world.clock, world.scheduler, world.seeded_settings, []
    )
    world.clock.advance(timedelta(days=1))

    say(world, "morning", stage_plan_answer("Ask about their week."))

    assert "Just revised" not in planner_sees(world)


def test_no_share_or_explore_curiosity_is_written_for_a_ready_formulation(
    world: World,
) -> None:
    understand_journey(world, supporting=3)

    end_conversation(
        world.client,
        world.chat_model,
        world.clock,
        world.scheduler,
        world.seeded_settings,
        "long day today",
        [],
    )

    assert formulation_curiosities(world.engine) == []


def test_a_revise_with_no_usable_rewrite_leaves_explore_together_open(
    world: World,
) -> None:
    formulation_id, journey_id = at_explore_together(world)
    world.chat_model.script_formulations("not json", "still not json")

    say(
        world,
        NOT_QUITE,
        stage_plan_answer("Say which part didn't fit."),
        journey_check_answer("revised", NOT_QUITE, "the fight, not pleasing them"),
    )

    journey = stored_journey(world, journey_id)
    assert step_status(journey, JourneyStepName.EXPLORE_TOGETHER) == (
        JourneyStepStatus.IN_PROGRESS
    )
    unchanged = stored_formulation(world.engine, formulation_id)
    assert (unchanged["status"], unchanged["revised_at"]) == ("exploring", None)


def test_a_no_to_explore_together_at_conversation_end_pauses_the_journey(
    world: World,
) -> None:
    _, journey_id = at_explore_together(world)
    say(world, "can we not do this", stage_plan_answer("Check gently."))
    [ask] = rows(world, "SELECT * FROM journey_asks")
    assert ask["raised_by"] == "zeph"

    end_now(world, {"item": 1, "answer": "no", "time": None, "outcome": None})

    assert stored_journey(world, journey_id).status == JourneyStatus.PAUSED


def test_a_clear_no_during_get_context_rests_the_journey_like_any_no(
    world: World,
) -> None:
    _, journey_id = understand_journey(world)
    say(world, "my sister cancelled on me again", stage_plan_answer("Ask about her."))
    [ask] = rows(world, "SELECT * FROM journey_asks")
    assert (ask["raised_by"], ask["starts_journey"]) == ("zeph", True)
    world.chat_model.script("ok, no worries")
    send_to_webhook(
        world.client, telegram_text_update("I don't want to talk about my sister")
    )

    end_now(world, {"item": 1, "answer": "no", "time": None, "outcome": None})

    [judging] = world.chat_model.journey_judging_calls
    assert "Step Get context of Understand" in judging.history[0].text
    journey = stored_journey(world, journey_id)
    assert (journey.status, journey.no_count) == (JourneyStatus.PAUSED, 1)
    assert journey.pause_until == world.clock.now() + timedelta(days=7)


def test_anything_but_a_no_during_get_context_leaves_the_journey_as_it_is(
    world: World,
) -> None:
    _, journey_id = understand_journey(world)
    say(world, "my sister cancelled on me again", stage_plan_answer("Ask about her."))

    end_now(world, {"item": 1, "answer": "brushed_off", "time": None, "outcome": None})

    journey = stored_journey(world, journey_id)
    assert (journey.status, journey.brush_offs) == (JourneyStatus.ACTIVE, 0)
    assert step_status(journey, JourneyStepName.GET_CONTEXT) == (
        JourneyStepStatus.IN_PROGRESS
    )


def test_a_time_agreed_at_get_context_after_a_drift_ask_is_kept(world: World) -> None:
    _, journey_id = understand_journey(world)
    say(world, "my sister cancelled on me again", stage_plan_answer("Ask about her."))
    agreed = "2026-11-12 20:00"

    end_now(world, {"item": 1, "answer": "time", "time": agreed, "outcome": None})

    get_context = next(
        step
        for step in stored_journey(world, journey_id).steps
        if step.step == JourneyStepName.GET_CONTEXT
    )
    assert get_context.scheduled_at is not None


def test_a_direct_question_is_planned_to_be_answered_first(
    world: World,
) -> None:
    at_explore_together(world)
    answer_first = "Answer 'am I wrong?' plainly first, with a small lean."
    wrapped_plan = (
        "They asked me straight out, so the reply answers it.\n"
        f"```json\n{stage_plan_answer(answer_first)}\n```"
    )

    say(world, "Am I wrong?", wrapped_plan)

    assert '"am I wrong?"' in planner_told(world)
    assert "answers it properly first" in planner_told(world)
    told = reply_told(world)
    assert answer_first in told
    assert FALLBACK_AIM not in told
    [plan] = rows(world, "SELECT * FROM stage_plans")
    assert plan["form"]["step_aim"] == answer_first


def test_after_a_pushback_on_naming_someone_the_planner_sees_its_earlier_asks(
    world: World,
) -> None:
    at_explore_together(world)
    ask_moment = "Ask for one real moment it happened."
    ask_friend = "Ask them to think of one specific friend."
    say(
        world,
        "when I haven't seen my friends in a long time",
        plan_with_prose_first(ask_moment),
    )
    say(world, "I held it I guess", plan_with_prose_first(ask_friend))

    say(
        world,
        "Do I really have to name a specific friend?",
        stage_plan_answer("Say no, they don't; work with what they told."),
    )

    shown = planner_sees(world)
    assert ask_moment in shown and ask_friend in shown
    assert "never ask them to name a person again" in planner_told(world)


def test_a_confused_message_is_planned_short_and_plain(world: World) -> None:
    at_explore_together(world)
    plain = "In two short lines, in their words: it's ok to feel hurt."

    say(
        world,
        "Too confusing the way you talk. Keep it simple please",
        plan_with_prose_first(plain),
    )

    assert "no labels" in planner_told(world)
    assert plain in reply_told(world)
