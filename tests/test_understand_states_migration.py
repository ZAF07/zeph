from uuid import UUID, uuid4

from sqlalchemy import Engine

from companion.adapters.postgres.database import migrate
from companion.adapters.postgres.repositories import build_postgres_repositories
from companion.core.journey_rules import STEP_GOALS, next_step
from companion.core.models import JourneyStepName
from tests.migration_helpers import add_user_with_a_message, downgrade_to, rows, run

OLD_VALIDATE_GOAL = (
    "Whether this possible reason explains their experiences: recognised, "
    "revised or rejected."
)
ACT_TIER_GOAL = "Whether they want to start looking at why, about their sleep."


def add_understand_journey(
    engine: Engine, user_id: str, steps: list[tuple[str, str, str]]
) -> str:
    """Store an Understand Journey with the given (step, status, goal) rows."""
    journey_id = str(uuid4())
    run(
        engine,
        "INSERT INTO journeys (id, user_id, stage, status, created_at, updated_at) "
        "VALUES (:id, :user_id, 'understand', 'active', now(), now())",
        id=journey_id,
        user_id=user_id,
    )
    for position, (step, status, goal) in enumerate(steps):
        run(
            engine,
            "INSERT INTO journey_steps (id, journey_id, position, stage, step, "
            "status, goal, updated_at) VALUES (:id, :journey_id, :position, "
            "'understand', :step, :status, :goal, now())",
            id=str(uuid4()),
            journey_id=journey_id,
            position=position,
            step=step,
            status=status,
            goal=goal,
        )
    return journey_id


def test_live_understand_journeys_keep_their_place_under_the_new_state_names(
    engine: Engine, database_url: str
) -> None:
    downgrade_to(database_url, "0189")
    try:
        ids = add_user_with_a_message(engine)
        at_validate = add_understand_journey(
            engine,
            ids["user"],
            [
                ("explore", "reached", ACT_TIER_GOAL),
                ("share", "reached", "an Admin's own goal"),
                ("validate", "in_progress", OLD_VALIDATE_GOAL),
                ("recognise", "pending", "x"),
            ],
        )
        run(
            engine,
            "INSERT INTO stage_plans (id, user_id, journey_id, step, form, made_at) "
            "VALUES (:id, :user_id, :journey_id, 'validate', "
            'CAST(\'{"step_aim": "Ask."}\' AS jsonb), now())',
            id=str(uuid4()),
            user_id=ids["user"],
            journey_id=at_validate,
        )
    finally:
        migrate(database_url)

    steps = rows(
        engine,
        "SELECT step, status, goal FROM journey_steps "
        f"WHERE journey_id = '{at_validate}' ORDER BY position",
    )
    assert [(row.step, row.status) for row in steps] == [
        ("get_context", "reached"),
        ("share", "reached"),
        ("explore_together", "in_progress"),
        ("aware", "pending"),
    ]
    assert [row.goal for row in steps[:3]] == [
        ACT_TIER_GOAL,
        "an Admin's own goal",
        STEP_GOALS[JourneyStepName.EXPLORE_TOGETHER],
    ]
    assert [row.step for row in rows(engine, "SELECT step FROM stage_plans")] == [
        "explore_together"
    ]
    [journey] = build_postgres_repositories(engine).journeys.list_for_user(
        UUID(ids["user"])
    )
    step = next_step(journey)
    assert step is not None and step.step == JourneyStepName.EXPLORE_TOGETHER
