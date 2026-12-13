"""The Journey Manager: the Due Journey, and Casual turns that leave Journeys alone.

ADR-0046, ADR-0051. Times are UTC, the test User's own time zone.
"""

from datetime import timedelta
from uuid import UUID

from sqlalchemy import text

from companion.adapters.postgres.repositories import build_postgres_repositories
from companion.core.direction_rules import (
    DUE_NOTE,
    KEPT_ON_JOURNEY_REASON,
    NATURAL_STOP_NOTE,
    OVERWHELMED_REASON,
)
from companion.core.journey_rules import understand_journey_for
from companion.core.models import JourneyStepName, JourneyStepStatus
from companion.core.stage_planner import RE_ANCHOR_NOTE
from companion.core.understand_planner import GET_CONTEXT_NOTE
from tests.fakes import (
    director_answer,
    journey_check_answer,
    stage_plan_answer,
    understanding_answer,
)
from tests.telegram_helpers import send_to_webhook, telegram_text_update
from tests.test_conversation_director import (
    PLAIN_NAME as REFLECT_NAME,
)
from tests.test_conversation_director import (
    directions,
    director_sees,
    started_reflect_journey,
)
from tests.test_formulation_sharing import (
    PLEASING_HYPOTHESIS,
    publish_pleasing,
    seed_formulation,
    the_user_id,
)
from tests.test_journeys import World, world
from tests.test_understand_stage_planner import (
    FITS,
    at_explore_together,
    latest_turn,
    planner_sees,
    reply_told,
    step_status,
    stored_journey,
)

__all__ = ["world"]

PULL_BACK_NAME = "when someone they count on seems to pull back"
YES_NAME = "saying yes to everyone"
PULL_BACK_HYPOTHESIS = (
    "They may go quiet and keep busy when someone close pulls back, to avoid "
    "feeling left."
)


def unstarted_understand_journey(
    world: World, plain_name: str, hypothesis: str, supporting: int
) -> UUID:
    """Store a Formulation and its Understand Journey at Explore, not started."""
    formulation_id = seed_formulation(
        world.engine,
        world.clock,
        publish_pleasing(world.engine, world.embedder),
        supporting=supporting,
        plain_name=plain_name,
        hypothesis=hypothesis,
    )
    repositories = build_postgres_repositories(world.engine)
    formulation = next(
        item
        for item in repositories.formulations.list_for_user(the_user_id(world.engine))
        if item.id == formulation_id
    )
    journey = understand_journey_for(formulation, world.clock.now())
    assert journey is not None
    repositories.journeys.save(journey)
    return journey.id


def two_unstarted_journeys(world: World) -> UUID:
    """Store two unstarted Understand Journeys, neither ready to share.

    Returns:
        The ID of the one with more supporting Observations.
    """
    unstarted_understand_journey(world, YES_NAME, PLEASING_HYPOTHESIS, 0)
    world.clock.advance(timedelta(minutes=1))
    return unstarted_understand_journey(world, PULL_BACK_NAME, PULL_BACK_HYPOTHESIS, 1)


def chat(
    world: World, message: str, director: str | None = None, plan: str | None = None
) -> None:
    """Send a message a minute after the last, scripting the Director and planner."""
    world.clock.advance(timedelta(minutes=1))
    if director is not None:
        world.chat_model.script_director(director)
    if plan is not None:
        world.chat_model.script_understand_stage_planner(plan)
    world.chat_model.script("haha nice")
    send_to_webhook(world.client, telegram_text_update(message))


def number_of(world: World, journey_id: UUID) -> int:
    """The number the Director lists a Journey by, when every Journey is listed."""
    journeys = build_postgres_repositories(world.engine).journeys.list_for_user(
        the_user_id(world.engine)
    )
    return 1 + [journey.id for journey in journeys].index(journey_id)


def journey_line(shown: str, name: str) -> str:
    """The line of the Director's Journey list naming a Journey."""
    return next(line for line in shown.splitlines() if f"] {name}:" in line)


def test_a_short_reply_in_a_casual_chat_starts_explore_on_the_due_journey(
    world: World,
) -> None:
    due_id = two_unstarted_journeys(world)
    chat(world, "hey!", director_answer("casual", None, "A hello, light chat."))
    chat(world, "work was fine, the usual")

    chat(
        world,
        "haha yeah",
        director_answer(
            "understand", number_of(world, due_id), "A short reply: an Opening."
        ),
        stage_plan_answer("Ask who they lean on when work gets busy."),
    )

    shown = director_sees(world)
    assert DUE_NOTE in journey_line(shown, PULL_BACK_NAME)
    assert DUE_NOTE not in journey_line(shown, YES_NAME)
    last = directions(world)[-1]
    assert (last["direction"], last["journey_id"]) == ("understand", due_id)
    assert step_status(stored_journey(world, due_id), JourneyStepName.GET_CONTEXT) == (
        JourneyStepStatus.IN_PROGRESS
    )
    told = reply_told(world)
    assert "Ask who they lean on when work gets busy." in told
    assert GET_CONTEXT_NOTE in told
    assert PULL_BACK_HYPOTHESIS not in told
    assert PLEASING_HYPOTHESIS not in told


def fade_pattern_of(world: World, journey_id: UUID) -> None:
    """Make a Journey's Pattern last seen longer ago than the fade time."""
    with world.engine.begin() as connection:
        connection.execute(
            text(
                "UPDATE patterns SET last_observed_at = :long_ago WHERE id = "
                "(SELECT f.pattern_id FROM formulations f JOIN journeys j "
                "ON j.formulation_id = f.id WHERE j.id = :journey_id)"
            ),
            {
                "long_ago": world.clock.now() - timedelta(days=91),
                "journey_id": journey_id,
            },
        )


def test_an_unstarted_journey_whose_pattern_faded_is_never_the_due_journey(
    world: World,
) -> None:
    faded_id = two_unstarted_journeys(world)
    fade_pattern_of(world, faded_id)

    chat(world, "hey!", director_answer("casual", None, "A hello, light chat."))

    shown = director_sees(world)
    assert DUE_NOTE not in journey_line(shown, PULL_BACK_NAME)
    assert DUE_NOTE in journey_line(shown, YES_NAME)


def test_an_overwhelmed_user_stays_casual_with_no_director_call(world: World) -> None:
    two_unstarted_journeys(world)
    world.chat_model.script_understanding(
        understanding_answer(mood="desperate", intensity="high", distress="overwhelmed")
    )

    chat(world, "I can't cope today")

    assert world.chat_model.director_calls == []
    [record] = directions(world)
    assert (record["direction"], record["reason"]) == ("casual", OVERWHELMED_REASON)


def test_mid_story_and_upset_messages_stay_casual_while_a_journey_is_due(
    world: World,
) -> None:
    due_id = two_unstarted_journeys(world)

    chat(
        world,
        "so my sister called and you won't believe what she said",
        director_answer("casual", None, "Mid-story: not an Opening."),
    )
    chat(
        world,
        "honestly I'm so upset about it",
        director_answer("casual", None, "Upset: not an Opening."),
    )

    assert [record["direction"] for record in directions(world)] == [
        "casual",
        "casual",
    ]
    for call in world.chat_model.director_calls:
        assert DUE_NOTE in journey_line(call.history[0].text, PULL_BACK_NAME)
    assert step_status(stored_journey(world, due_id), JourneyStepName.GET_CONTEXT) == (
        JourneyStepStatus.PENDING
    )


def test_after_a_step_is_reached_no_journey_is_due_for_the_rest_of_it(
    world: World,
) -> None:
    _, journey_id = at_explore_together(world)
    unstarted_understand_journey(world, PULL_BACK_NAME, PULL_BACK_HYPOTHESIS, 1)

    world.chat_model.script_journey_check(
        journey_check_answer("aware", FITS, "names a real moment")
    )
    chat(
        world,
        f"yeah, {FITS}, I said yes before he finished",
        director_answer("understand", number_of(world, journey_id), "An Opening."),
        stage_plan_answer("Ask for a moment it happened.", True),
    )
    assert step_status(
        stored_journey(world, journey_id), JourneyStepName.EXPLORE_TOGETHER
    ) == (JourneyStepStatus.REACHED)
    chat(world, "haha yeah anyway", director_answer("casual", None, "Natural stop."))

    shown = director_sees(world)
    assert NATURAL_STOP_NOTE in shown
    assert DUE_NOTE not in shown
    assert directions(world)[-1]["direction"] == "casual"


def test_a_started_journey_is_carried_on_at_the_first_opening_of_a_conversation(
    world: World,
) -> None:
    journey_id = started_reflect_journey(world)
    world.chat_model.script_reflect_stage_planner(
        stage_plan_answer("Ask what saying yes means to them."),
        stage_plan_answer("Ask for one more time it happened."),
    )

    chat(world, "hey, how's it going", director_answer("reflect", 1, "A hello."))

    shown = director_sees(world)
    assert "Current Direction: none yet" in shown
    assert DUE_NOTE in journey_line(shown, REFLECT_NAME)
    assert directions(world)[-1]["journey_id"] == journey_id
    assert RE_ANCHOR_NOTE in reply_told(world)

    chat(world, "sure, go on", director_answer("reflect", 1, "Holding it."))

    assert RE_ANCHOR_NOTE not in reply_told(world)


def journey_asks(world: World) -> int:
    """How many Journey asks are kept, in every Conversation."""
    with world.engine.connect() as connection:
        return connection.execute(
            text("SELECT count(*) FROM journey_asks")
        ).scalar_one()


def test_casual_turns_leave_the_journey_alone_and_going_on_plans_from_its_state(
    world: World,
) -> None:
    _, journey_id = at_explore_together(world)

    chat(world, "Morning, I'm sick", director_answer("casual", None, "Just care."))

    assert "journey_check" not in latest_turn(world)
    assert "understand_stage_planner" not in latest_turn(world)
    casual_input = world.chat_model.casual_planner_calls[-1].history[0].text
    assert PLEASING_HYPOTHESIS not in casual_input
    assert "Explore it together" not in casual_input
    assert journey_asks(world) == 0
    assert step_status(
        stored_journey(world, journey_id), JourneyStepName.EXPLORE_TOGETHER
    ) == (JourneyStepStatus.PENDING)

    chat(
        world,
        "Nah I'm good to go on",
        director_answer("journey", 1, "They want to go on."),
        stage_plan_answer("Carry on from where it was."),
    )

    turn = latest_turn(world)
    assert turn.index("journey_check") < turn.index("understand_stage_planner")
    assert "Understand, state Explore it together." in planner_sees(world)
    on_journey = directions(world)[-1]
    assert (on_journey["direction"], on_journey["journey_id"]) == (
        "understand",
        journey_id,
    )
    assert journey_asks(world) == 1

    chat(
        world,
        "What do you mean?",
        director_answer("casual", None, "Mid-topic, waiting on Zeph."),
        stage_plan_answer("Say plainly what Zeph meant."),
    )

    assert "understand_stage_planner" in latest_turn(world)
    kept = directions(world)[-1]
    assert (kept["direction"], kept["journey_id"], kept["reason"]) == (
        "understand",
        journey_id,
        KEPT_ON_JOURNEY_REASON,
    )

    chat(
        world,
        "can we stop this for now",
        director_answer(
            "casual", None, "They want to stop.", leave_reason="asked_to_stop"
        ),
    )

    assert "understand_stage_planner" not in latest_turn(world)
    assert directions(world)[-1]["direction"] == "casual"
