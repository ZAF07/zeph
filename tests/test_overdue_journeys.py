from datetime import timedelta
from uuid import UUID, uuid4

from sqlalchemy import text

from companion.adapters.postgres.repositories import build_postgres_repositories
from companion.core.direction_rules import (
    COMMITMENT_FIRST_REASON,
    DUE_NOTE,
    OVERDUE_NOTE,
)
from companion.core.models import (
    Curiosity,
    CuriosityAim,
    CuriosityChanges,
    CuriositySensitivity,
    CuriosityState,
    JourneyStepName,
    JourneyStepStatus,
)
from companion.core.timing import users_today
from tests.fakes import casual_planner_answer, director_answer, stage_plan_answer
from tests.test_conversation_director import directions, director_sees
from tests.test_formulation_sharing import the_user_id
from tests.test_journey_manager import (
    PULL_BACK_HYPOTHESIS,
    PULL_BACK_NAME,
    chat,
    journey_line,
    unstarted_understand_journey,
)
from tests.test_journeys import World, end_now, world
from tests.test_recent_messages import change_settings
from tests.test_understand_stage_planner import step_status, stored_journey

__all__ = ["world"]

WINDING_DOWN = "yeah the move is mostly sorted now, just a few boxes left"
CALL_MUM = "Did you call your mum?"


def due_count(world: World, journey_id: UUID) -> int:
    """The Journey's stored count of Conversations it was due in."""
    with world.engine.connect() as connection:
        count = connection.execute(
            text("SELECT due_conversations FROM journeys WHERE id = :id"),
            {"id": journey_id},
        ).scalar_one()
    return int(count)


def set_due_count(world: World, journey_id: UUID, count: int) -> None:
    """Set the Journey's count of Conversations it was due in, as /run does."""
    with world.engine.begin() as connection:
        connection.execute(
            text("UPDATE journeys SET due_conversations = :count WHERE id = :id"),
            {"id": journey_id, "count": count},
        )


def casual_conversation(world: World, message: str) -> None:
    """One Conversation where the Due Journey is shown and the Director stays Casual."""
    chat(world, message, director_answer("casual", None, "Not an Opening."))
    end_now(world)


def add_commitment_due_today(world: World) -> UUID:
    """Store a waiting commitment follow-up whose "ask by" day is today."""
    today = users_today(None, world.clock.now())
    curiosity = Curiosity(
        id=uuid4(),
        user_id=the_user_id(world.engine),
        question=CALL_MUM,
        why="They said they'd call her today.",
        not_before=None,
        sensitivity=CuriositySensitivity.LOW,
        state=CuriosityState.WAITING,
        created_at=world.clock.now() - timedelta(days=1),
        aim=CuriosityAim.COMMITMENT,
        not_after=today,
    )
    build_postgres_repositories(world.engine).curiosities.save_changes(
        CuriosityChanges(added=[curiosity], updated=[], reactions={})
    )
    return curiosity.id


def curiosity_state(world: World, curiosity_id: UUID) -> str:
    """A Curiosity's stored state."""
    with world.engine.connect() as connection:
        state = connection.execute(
            text("SELECT state FROM curiosities WHERE id = :id"),
            {"id": curiosity_id},
        ).scalar_one()
    return str(state)


def test_the_due_count_goes_up_per_conversation_and_it_is_overdue_at_two(
    world: World,
) -> None:
    journey_id = unstarted_understand_journey(
        world, PULL_BACK_NAME, PULL_BACK_HYPOTHESIS, 1
    )

    casual_conversation(world, "so my sister called and you won't believe it")
    assert due_count(world, journey_id) == 1
    assert OVERDUE_NOTE not in director_sees(world)

    casual_conversation(world, "ugh, the landlord again, let me tell you")
    assert due_count(world, journey_id) == 2

    chat(
        world,
        WINDING_DOWN,
        director_answer("understand", 1, "Overdue, and the topic is winding down."),
        stage_plan_answer("Ask who they lean on when a move gets hectic."),
    )

    line = journey_line(director_sees(world), PULL_BACK_NAME)
    assert DUE_NOTE in line
    assert OVERDUE_NOTE in line
    last = directions(world)[-1]
    assert (last["direction"], last["journey_id"]) == ("understand", journey_id)
    assert step_status(
        stored_journey(world, journey_id), JourneyStepName.GET_CONTEXT
    ) == (JourneyStepStatus.IN_PROGRESS)

    end_now(world)
    assert due_count(world, journey_id) == 0


def test_an_overdue_journey_still_stays_casual_for_an_upset_message(
    world: World,
) -> None:
    journey_id = unstarted_understand_journey(
        world, PULL_BACK_NAME, PULL_BACK_HYPOTHESIS, 1
    )
    set_due_count(world, journey_id, 2)

    chat(
        world,
        "honestly I'm really upset about how she said it",
        director_answer("casual", None, "Upset: not even an overdue Opening."),
    )

    assert OVERDUE_NOTE in journey_line(director_sees(world), PULL_BACK_NAME)
    assert directions(world)[-1]["direction"] == "casual"
    assert step_status(
        stored_journey(world, journey_id), JourneyStepName.GET_CONTEXT
    ) == (JourneyStepStatus.PENDING)
    end_now(world)
    assert due_count(world, journey_id) == 3


def test_a_commitment_follow_up_due_today_goes_first_then_the_journey_starts(
    world: World,
) -> None:
    journey_id = unstarted_understand_journey(
        world, PULL_BACK_NAME, PULL_BACK_HYPOTHESIS, 1
    )
    curiosity_id = add_commitment_due_today(world)
    world.chat_model.script_casual_planner(
        casual_planner_answer(bring_up=[{"curiosity": 1, "how": "lead"}])
    )
    world.chat_model.script_asked_check("yes")

    chat(world, "hey!", director_answer("understand", 1, "A hello: an Opening."))

    assert DUE_NOTE not in director_sees(world)
    first = directions(world)[-1]
    assert (first["direction"], first["due_journey_id"], first["reason"]) == (
        "casual",
        None,
        COMMITMENT_FIRST_REASON,
    )
    assert step_status(
        stored_journey(world, journey_id), JourneyStepName.GET_CONTEXT
    ) == (JourneyStepStatus.PENDING)
    assert curiosity_state(world, curiosity_id) == "raised"

    chat(
        world,
        "haha yeah I did, she was happy",
        director_answer("understand", 1, "A short happy reply: an Opening."),
        stage_plan_answer("Ask who they lean on when family news lands."),
    )

    assert DUE_NOTE in journey_line(director_sees(world), PULL_BACK_NAME)
    last = directions(world)[-1]
    assert (last["direction"], last["journey_id"], last["due_journey_id"]) == (
        "understand",
        journey_id,
        journey_id,
    )
    assert step_status(
        stored_journey(world, journey_id), JourneyStepName.GET_CONTEXT
    ) == (JourneyStepStatus.IN_PROGRESS)


def test_a_commitment_follow_up_due_tomorrow_does_not_hold_the_journey_back(
    world: World,
) -> None:
    unstarted_understand_journey(world, PULL_BACK_NAME, PULL_BACK_HYPOTHESIS, 1)
    curiosity_id = add_commitment_due_today(world)
    with world.engine.begin() as connection:
        connection.execute(
            text("UPDATE curiosities SET not_after = not_after + 1 WHERE id = :id"),
            {"id": curiosity_id},
        )

    chat(world, "hey!", director_answer("casual", None, "A hello."))

    assert DUE_NOTE in journey_line(director_sees(world), PULL_BACK_NAME)


def test_a_commitment_follow_up_the_casual_reply_may_not_ask_does_not_hold_it_back(
    world: World,
) -> None:
    unstarted_understand_journey(world, PULL_BACK_NAME, PULL_BACK_HYPOTHESIS, 1)
    add_commitment_due_today(world)
    change_settings(
        world.client, world.auth_verifier, {"curiosities_per_conversation": 0}
    )

    chat(world, "hey!", director_answer("casual", None, "A hello."))

    assert DUE_NOTE in journey_line(director_sees(world), PULL_BACK_NAME)
