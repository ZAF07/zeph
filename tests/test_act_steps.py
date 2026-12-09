import json
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, text

from tests.fakes import (
    DEFAULT_FOLLOW_UP_MESSAGE,
    FakeAuthVerifier,
    FakeChatChannel,
    FakeClock,
    FakeEmbedder,
    FakeScheduler,
    ScriptedChatModel,
    director_answer,
    stage_plan_answer,
    understanding_answer,
)
from tests.knowledge_base_helpers import add_knowledge, knowledge_version
from tests.telegram_helpers import (
    TELEGRAM_CHAT_ID,
    auth_headers,
    connect_telegram,
    owner_headers,
    send_to_webhook,
    telegram_text_update,
)
from tests.test_act_tier_direct_ask import ASK as DIRECT_ASK
from tests.test_act_tier_direct_ask import QUOTE as DIRECT_ASK_QUOTE
from tests.test_act_tier_direct_ask import act_ask, on_direct_ask
from tests.test_conversation import set_platform_setting
from tests.test_curiosities import casual_planner_sees
from tests.test_curiosity_pace_in_replies import send
from tests.test_formulation_sharing import PLEASING_HYPOTHESIS, the_user_id
from tests.test_journeys import (
    World,
    end_now,
    give_tier,
    invitations,
    number_of,
    rows,
)
from tests.test_reflect_steps import (
    EDIT_PUBLISHED,
    ORIGINS_SAID,
    SEE_NOW,
    home,
    item_id_of,
    judged,
    ready,
    take,
)

GOAL_SAID = "I want to say no to extra work without feeling awful"
PRACTICE = "Pause before yes"
PRACTICE_STEP = "Take one slow breath before answering any request"
PRACTICE_NOT_WHEN = "Right after a panic attack"
OTHER_PRACTICE = "Evening review of the day"
OBSTACLE = "Forgetting in the moment"
SIGN = "Saying no feels a little less scary"
TRIED_SAID = "I paused before saying yes to Dave and it felt strange but good"
ACT_HEADINGS = ("Steps:", "Dose:", "Signs it's working:", "Obstacles:")


@pytest.fixture
def world(
    client: TestClient,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    embedder: FakeEmbedder,
    clock: FakeClock,
    scheduler: FakeScheduler,
    seeded_settings: dict[str, Any],
    engine: Engine,
) -> World:
    """A User connected to Telegram, with the app's fakes."""
    connect_telegram(client, auth_verifier, chat_channel)
    return World(
        client,
        auth_verifier,
        chat_model,
        embedder,
        clock,
        scheduler,
        seeded_settings,
        engine,
    )


def change_tier(world: World, tier: str) -> None:
    """Change the User's own Tier, set earlier."""
    with world.engine.begin() as connection:
        connection.execute(text("UPDATE user_tiers SET tier = :tier"), {"tier": tier})


def reflected(world: World, tier: str = "act") -> UUID:
    """A User of a Tier whose Reflect Journey just ended with a Reflection.

    Returns:
        The knowledge item of the Journey's Formulation.
    """
    item_id = ready(world, "what_i_see_now", origins=ORIGINS_SAID)
    change_tier(world, tier)
    take(world)
    send(world.client, world.chat_model, world.clock, f"you know, {SEE_NOW}")
    judged(world, "reached", SEE_NOW)
    return item_id


def ask_act_invitation(world: World, message: str = "hey") -> str:
    """Send a message whose Casual Planner asks the "start Act" invitation.

    The Curiosity pace is set to need no replies since the last one raised.
    """
    set_platform_setting(world.engine, "curiosity_replies_between", 0)
    world.clock.advance(timedelta(minutes=1))
    shown_before = casual_planner_sees(world.client, world.chat_model, "just got home")
    number = number_of(shown_before, "Invite them to turn what they now see")
    send(
        world.client,
        world.chat_model,
        world.clock,
        message,
        bring_up=[{"curiosity": number, "how": "weave"}],
    )
    return shown_before


def act_journey(world: World) -> dict[str, Any]:
    """The one Act Journey."""
    [journey] = rows(world, "SELECT * FROM journeys WHERE stage = 'act'")
    return journey


def act_steps(world: World) -> dict[str, dict[str, Any]]:
    """The Act Journey's steps, by step name."""
    return {
        row["step"]: row
        for row in rows(
            world,
            "SELECT s.* FROM journey_steps s JOIN journeys j ON j.id = s.journey_id "
            "WHERE j.stage = 'act' ORDER BY s.position",
        )
    }


def take_act_step(
    world: World,
    message: str = "hello again",
    plan: str | None = None,
    check: str | None = None,
    journey: int = 1,
) -> str:
    """Send a message the Director puts on the Act Journey, a minute later.

    Returns:
        What the Act Stage Planner was shown; "" when it wasn't called.
    """
    world.clock.advance(timedelta(minutes=1))
    planner_calls = world.chat_model.act_stage_planner_calls
    calls_before = len(planner_calls)
    world.chat_model.script_director(director_answer("act", journey, "On it."))
    world.chat_model.script_act_stage_planner(plan or stage_plan_answer("Ask on."))
    if check is not None:
        world.chat_model.script_step_check(check)
    world.chat_model.script("mm, tell me more")
    send_to_webhook(world.client, telegram_text_update(message))
    if len(planner_calls) == calls_before:
        return ""
    return planner_calls[-1].history[0].text


def the_change_plan(world: World) -> dict[str, Any]:
    """The one stored Change Plan."""
    [change_plan] = rows(world, "SELECT * FROM change_plans")
    return change_plan


def test_a_reflection_for_an_act_user_leads_to_a_start_act_invitation(
    world: World,
) -> None:
    reflected(world)

    journey = act_journey(world)
    assert journey["status"] == "active"
    assert list(act_steps(world)) == [
        "choose_a_change",
        "pick_a_practice",
        "plan",
        "try_and_follow_up",
        "review",
    ]
    waiting = [row for row in invitations(world) if row["state"] == "waiting"]
    [invitation] = waiting
    assert invitation["journey_step_id"] == act_steps(world)["choose_a_change"]["id"]
    assert "Invite them to turn what they now see" in invitation["question"]


def test_a_reflection_for_a_reflect_user_leads_to_no_act_invitation(
    world: World,
) -> None:
    reflected(world, tier="reflect")

    assert rows(world, "SELECT * FROM journeys WHERE stage = 'act'") == []
    assert [row for row in invitations(world) if row["state"] == "waiting"] == []


def test_the_act_invitation_shows_no_start_act_lines_and_yes_starts_choose_a_change(
    world: World,
) -> None:
    reflected(world)
    world.clock.advance(timedelta(days=1))

    shown = ask_act_invitation(world)
    end_now(world, {"item": 1, "answer": "now", "time": None, "outcome": None})

    assert "Invite them to turn what they now see" in shown
    assert world.seeded_settings["invitation_lines_start_act"][0] not in shown
    assert world.seeded_settings["invitation_lines_start_reflect"][0] not in shown
    judged_text = world.chat_model.journey_judging_calls[-1].history[0].text
    assert "[1] Stage invitation: start Act" in judged_text
    assert act_steps(world)["choose_a_change"]["status"] == "in_progress"


ACT_ORDER = [
    "choose_a_change",
    "pick_a_practice",
    "plan",
    "try_and_follow_up",
    "review",
]


def publish_practice(
    world: World,
    name: str = PRACTICE,
    definition: str = (
        "When they go along with what others ask, they pause and breathe before "
        "saying yes, so keeping others pleased stops coming first."
    ),
    targets: UUID | None = None,
    explanation: str = "Saying no can feel less safe than keeping others pleased.",
) -> UUID:
    """Publish a practice with its Act fields, linked `targets` an item if given."""
    version_id = add_knowledge(
        world.engine,
        world.embedder,
        knowledge_version(name, definition, explanation=explanation, type="practice"),
    )
    with world.engine.begin() as connection:
        connection.execute(text(EDIT_PUBLISHED))
        connection.execute(
            text(
                "UPDATE knowledge_versions SET steps = CAST(:steps AS jsonb), "
                "dose = CAST(:dose AS jsonb), not_when = CAST(:not_when AS jsonb), "
                "obstacles = CAST(:obstacles AS jsonb), signs_its_working = :signs "
                "WHERE id = :id"
            ),
            {
                "steps": json.dumps(
                    [
                        {
                            "do": f"{name}: {PRACTICE_STEP}",
                            "how_long": "one breath",
                            "notice": "the urge to agree",
                        }
                    ]
                ),
                "dose": json.dumps(
                    {
                        "how_long": "a few seconds",
                        "how_often": "every request",
                        "try_for": "two weeks",
                    }
                ),
                "not_when": json.dumps(
                    [{"situation": f"{name}: {PRACTICE_NOT_WHEN}", "why": "Too much."}]
                ),
                "obstacles": json.dumps(
                    [
                        {
                            "obstacle": OBSTACLE,
                            "feels_like": "You only remember after.",
                            "way_through": "Put a note on your desk.",
                        }
                    ]
                ),
                "signs": [SIGN],
                "id": version_id,
            },
        )
        if targets is not None:
            connection.execute(
                text(
                    "INSERT INTO knowledge_links (from_item_id, to_item_id, kind) "
                    "VALUES (:from_item, :to_item, 'targets')"
                ),
                {"from_item": item_id_of(world, version_id), "to_item": targets},
            )
    return version_id


def acting(world: World) -> UUID:
    """An Act User who said yes to Act after their Reflection.

    The weekly cap on Journey asks is raised, so each test's steps are taken.

    Returns:
        The knowledge item of the Journey's Formulation.
    """
    set_platform_setting(world.engine, "journey_asks_per_week", 50)
    item_id = reflected(world)
    world.clock.advance(timedelta(days=1))
    ask_act_invitation(world)
    end_now(world, {"item": 1, "answer": "now", "time": None, "outcome": None})
    world.clock.advance(timedelta(days=1))
    return item_id


def at_act_step(
    world: World, step: str, practice: UUID | None = None, **plan: Any
) -> None:
    """Put the Act Journey at a step: every step before it reached, a Change Plan."""
    journey_id = act_journey(world)["id"]
    with world.engine.begin() as connection:
        for name in ACT_ORDER[: ACT_ORDER.index(step)]:
            connection.execute(
                text(
                    "UPDATE journey_steps SET status = 'reached', reached_at = :now "
                    "WHERE step = :step AND journey_id = :journey"
                ),
                {"now": world.clock.now(), "step": name, "journey": journey_id},
            )
        if step != "choose_a_change":
            connection.execute(
                text(
                    "INSERT INTO change_plans (id, user_id, journey_id, goal, "
                    "practice_version_id, practice_name, plan_when, plan_where, "
                    "plan_how_often, review_result, status, created_at, updated_at) "
                    "VALUES (:id, :user, :journey, :goal, :practice, :name, :when, "
                    ":where, :how_often, :review_result, 'active', :now, :now)"
                ),
                {
                    "id": uuid4(),
                    "user": the_user_id(world.engine),
                    "journey": journey_id,
                    "goal": GOAL_SAID,
                    "practice": practice,
                    "name": PRACTICE if practice else "",
                    "when": plan.get("when", ""),
                    "where": plan.get("where", ""),
                    "how_often": plan.get("how_often", ""),
                    "review_result": plan.get("review_result"),
                    "now": world.clock.now(),
                },
            )


def test_choose_a_change_reads_no_knowledge(world: World) -> None:
    acting(world)

    shown = take_act_step(world)

    assert "Act, step Choose a change." in shown
    assert "in their own words, what they want to be different" in shown
    assert "The knowledge it rests on" not in shown
    assert not any(heading in shown for heading in ACT_HEADINGS)


def test_pick_a_practice_is_shown_linked_practices_with_steps_dose_and_not_when(
    world: World,
) -> None:
    item_id = acting(world)
    publish_practice(world, targets=item_id)
    publish_practice(
        world, name=OTHER_PRACTICE, definition="A calm look back at bedtime."
    )
    at_act_step(world, "pick_a_practice")

    shown = take_act_step(world)

    assert "Act, step Pick a practice." in shown
    assert f"{PRACTICE} (practice" in shown
    assert f"{PRACTICE}: {PRACTICE_STEP}" in shown
    assert "Dose: a few seconds, every request; try it for two weeks" in shown
    assert f"{PRACTICE}: {PRACTICE_NOT_WHEN}" in shown
    assert "never offer a practice whose situation fits theirs" in shown
    assert f'- Goal: "{GOAL_SAID}" (no context' in shown
    assert OTHER_PRACTICE not in shown
    assert "Obstacles:" not in shown
    assert "Signs it's working:" not in shown


def test_pick_a_practice_reads_the_reflection_and_the_origins_outcome(
    world: World,
) -> None:
    item_id = acting(world)
    publish_practice(world, targets=item_id)
    at_act_step(world, "pick_a_practice")

    shown = take_act_step(world)

    assert f'- What they now see: "{SEE_NOW}"' in shown
    assert f'- Where they said it may have started: "{ORIGINS_SAID}"' in shown
    assert "Say why it fits what they found" in shown


def test_with_no_linked_practice_one_found_by_meaning_is_shown(world: World) -> None:
    acting(world)
    publish_practice(
        world, definition=PLEASING_HYPOTHESIS, explanation=PLEASING_HYPOTHESIS
    )
    at_act_step(world, "pick_a_practice")

    shown = take_act_step(world)

    assert f"{PRACTICE} (practice" in shown


def test_practices_now_with_no_formulation_finds_practices_from_the_goal(
    world: World,
) -> None:
    give_tier(world, "act")
    publish_practice(
        world,
        definition=DIRECT_ASK_QUOTE,
        explanation=DIRECT_ASK_QUOTE,
    )
    on_direct_ask(world, DIRECT_ASK, act_ask())
    on_direct_ask(world, "just practices please", act_ask(practices_now=True))
    end_now(world)
    world.clock.advance(timedelta(days=1))

    shown = take_act_step(world)

    assert "Act, step Pick a practice." in shown
    assert f"{PRACTICE} (practice" in shown
    assert f'- Goal: "{DIRECT_ASK_QUOTE}"' in shown
    assert "What they found when they reflected" not in shown
    steps = act_steps(world)
    assert (steps["choose_a_change"]["status"], steps["pick_a_practice"]["status"]) == (
        "skipped",
        "in_progress",
    )


def test_plan_reads_only_the_chosen_practices_dose(world: World) -> None:
    item_id = acting(world)
    at_act_step(world, "plan", practice=publish_practice(world, targets=item_id))

    shown = take_act_step(world)

    assert "Act, step Plan." in shown
    assert "The practice they chose:" in shown
    assert "Dose: a few seconds, every request" in shown
    assert "Steps:" not in shown
    assert "Obstacles:" not in shown
    assert "days and times you will follow up" in shown


def test_try_and_follow_up_reads_the_obstacles_and_the_plan(world: World) -> None:
    item_id = acting(world)
    at_act_step(
        world,
        "try_and_follow_up",
        practice=publish_practice(world, targets=item_id),
        when="before replying to requests",
        how_often="every request",
    )

    shown = take_act_step(world)

    assert "Act, step Try and follow up." in shown
    assert f"- {OBSTACLE}: You only remember after. Way through:" in shown
    assert "The plan they agreed: when: before replying to requests" in shown
    assert "Dose:" not in shown
    assert "Signs it's working:" not in shown


def test_review_reads_the_signs_and_after_unsure_asks_plainly(world: World) -> None:
    item_id = acting(world)
    at_act_step(
        world,
        "review",
        practice=publish_practice(world, targets=item_id),
        review_result="unsure",
    )

    shown = take_act_step(world)

    assert "Act, step Review." in shown
    assert f"- {SIGN}" in shown
    assert "Last time it wasn't clear how it's going" in shown
    assert "Obstacles:" not in shown


def judge_act(world: World, answer: str, **fields: Any) -> None:
    """End the Conversation, judging the one Act step taken."""
    end_now(world, {"item": 1, "answer": answer, "time": None, **fields})


def utc_text(at: datetime) -> str:
    """A time as the judging call writes it, for a User with no time zone."""
    return at.astimezone(UTC).strftime("%Y-%m-%d %H:%M")


def test_choose_a_change_reached_in_their_words_makes_the_change_plan(
    world: World,
) -> None:
    acting(world)
    take_act_step(world)
    send(world.client, world.chat_model, world.clock, f"honestly {GOAL_SAID}")

    judge_act(world, "reached", outcome=GOAL_SAID)

    change_plan = the_change_plan(world)
    assert (change_plan["goal"], change_plan["status"]) == (GOAL_SAID, "active")
    assert change_plan["journey_id"] == act_journey(world)["id"]
    assert act_steps(world)["choose_a_change"]["status"] == "reached"


def test_choose_a_change_not_in_their_words_makes_no_change_plan(world: World) -> None:
    acting(world)
    take_act_step(world)
    send(world.client, world.chat_model, world.clock, "dunno, maybe something")

    judge_act(world, "reached", outcome="They want to be more assertive")

    assert rows(world, "SELECT * FROM change_plans") == []
    assert act_steps(world)["choose_a_change"]["status"] == "in_progress"


def test_pick_a_practice_keeps_the_practice_they_chose_among_those_shown(
    world: World,
) -> None:
    item_id = acting(world)
    version_id = publish_practice(world, targets=item_id)
    at_act_step(world, "pick_a_practice")
    take_act_step(world)
    send(world.client, world.chat_model, world.clock, "the pause one sounds good")

    judge_act(world, "reached", outcome=None, practice=PRACTICE.upper())

    judged_text = world.chat_model.journey_judging_calls[-1].history[0].text
    assert f'Practices Zeph could offer: "{PRACTICE}"' in judged_text
    change_plan = the_change_plan(world)
    assert (change_plan["practice_version_id"], change_plan["practice_name"]) == (
        version_id,
        PRACTICE,
    )
    assert act_steps(world)["pick_a_practice"]["status"] == "reached"


def test_a_practice_not_shown_is_not_kept(world: World) -> None:
    item_id = acting(world)
    publish_practice(world, targets=item_id)
    at_act_step(world, "pick_a_practice")
    take_act_step(world)
    send(world.client, world.chat_model, world.clock, "maybe yoga?")

    judge_act(world, "reached", outcome=None, practice="Yoga")

    assert the_change_plan(world)["practice_version_id"] is None
    assert act_steps(world)["pick_a_practice"]["status"] == "in_progress"


def planned(world: World, *days_ahead: float) -> list[datetime]:
    """Agree the plan at the Plan step, with Follow-up times some days ahead.

    Returns:
        The Follow-up times agreed, in the order given.
    """
    item_id = acting(world)
    at_act_step(world, "plan", practice=publish_practice(world, targets=item_id))
    take_act_step(world)
    send(world.client, world.chat_model, world.clock, "mornings at my desk, daily")
    now = world.clock.now().replace(second=0, microsecond=0)
    times = [now + timedelta(days=days) for days in days_ahead]
    judge_act(
        world,
        "reached",
        outcome=None,
        plan={
            "when": "every morning",
            "where": "at my desk",
            "how_often": "daily",
            "follow_up_times": [utc_text(at) for at in times],
        },
    )
    return times


def test_the_plan_stores_its_follow_up_times_and_schedules_the_try_and_review(
    world: World,
) -> None:
    second, first = planned(world, 7, 5)

    change_plan = the_change_plan(world)
    assert (
        change_plan["plan_when"],
        change_plan["plan_where"],
        change_plan["plan_how_often"],
    ) == ("every morning", "at my desk", "daily")
    assert change_plan["follow_up_times"] == [first, second]
    steps = act_steps(world)
    assert steps["plan"]["status"] == "reached"
    trying = steps["try_and_follow_up"]
    assert (trying["status"], trying["scheduled_at"]) == ("in_progress", first)
    assert steps["review"]["scheduled_at"] == change_plan["review_at"]
    assert change_plan["review_at"] == world.clock.now() + timedelta(days=14)


def test_08_sends_the_follow_up_at_the_first_try_time(
    world: World, chat_channel: FakeChatChannel
) -> None:
    [first] = planned(world, 5)
    chat_channel.sent.clear()

    world.clock.advance(first - world.clock.now())
    world.scheduler.tick()

    assert DEFAULT_FOLLOW_UP_MESSAGE in chat_channel.texts_sent_to(TELEGRAM_CHAT_ID)
    [follow_up] = rows(world, "SELECT * FROM journey_follow_ups")
    assert follow_up["covered"].startswith("Act, step Try and follow up")
    told = world.chat_model.journey_follow_up_calls[-1].history[0].text
    assert f"The practice they chose: {PRACTICE}" in told
    assert "The plan they agreed: when: every morning" in told


def test_a_try_is_kept_and_the_step_moves_to_the_next_time(world: World) -> None:
    first, second = planned(world, 3, 5)
    world.clock.advance(first - world.clock.now())
    take_act_step(world)
    send(world.client, world.chat_model, world.clock, f"so {TRIED_SAID}")

    judge_act(world, "reached", outcome=TRIED_SAID)

    [tried] = the_change_plan(world)["tries"]
    assert tried["how_it_went"] == TRIED_SAID
    trying = act_steps(world)["try_and_follow_up"]
    assert (trying["status"], trying["scheduled_at"]) == ("in_progress", second)


def test_a_missed_try_still_moves_the_follow_up_to_the_next_time(world: World) -> None:
    first, second = planned(world, 3, 5)
    world.clock.advance(first - world.clock.now())
    take_act_step(world)
    send(world.client, world.chat_model, world.clock, "anyway what's new with you")

    judge_act(world, "brushed_off", outcome=None)

    assert the_change_plan(world)["tries"] == []
    assert act_steps(world)["try_and_follow_up"]["scheduled_at"] == second


def at_review(world: World) -> None:
    """Get to the Review: one try, then its time comes and Zeph takes it."""
    [first] = planned(world, 3)
    world.clock.advance(first - world.clock.now())
    take_act_step(world)
    send(world.client, world.chat_model, world.clock, f"so {TRIED_SAID}")
    judge_act(world, "reached", outcome=TRIED_SAID)
    review_at = the_change_plan(world)["review_at"]
    world.clock.advance(review_at - world.clock.now() + timedelta(minutes=1))
    take_act_step(world)


@pytest.mark.parametrize(
    ("answer", "journey_status", "open_steps"),
    [
        ("part_of_life", "ended", []),
        ("needs_adjusting", "active", ["plan", "try_and_follow_up", "review"]),
        (
            "not_working",
            "active",
            ["pick_a_practice", "plan", "try_and_follow_up", "review"],
        ),
        ("unsure", "active", ["review"]),
    ],
)
def test_each_review_result_moves_the_journey_as_agreed(
    world: World, answer: str, journey_status: str, open_steps: list[str]
) -> None:
    at_review(world)
    send(world.client, world.chat_model, world.clock, "hmm, it's been interesting")

    judge_act(world, answer, outcome=None)

    change_plan = the_change_plan(world)
    assert change_plan["review_result"] == answer
    assert change_plan["status"] == (
        "completed" if answer == "part_of_life" else "active"
    )
    assert act_journey(world)["status"] == journey_status
    assert [
        name
        for name, step in act_steps(world).items()
        if step["status"] in ("pending", "in_progress")
    ] == open_steps


def test_after_unsure_zeph_asks_and_after_not_working_the_practice_is_left_out(
    world: World,
) -> None:
    at_review(world)
    judge_act(world, "unsure", outcome=None)
    world.clock.advance(timedelta(days=1))

    assert "Last time it wasn't clear how it's going" in take_act_step(world)

    judge_act(world, "not_working", outcome=None)
    world.clock.advance(timedelta(days=1))
    shown = take_act_step(world)
    assert "Act, step Pick a practice." in shown
    assert f"{PRACTICE} (practice" not in shown


def test_home_shows_change_plans_and_a_user_can_delete_one(world: World) -> None:
    planned(world, 3)
    headers = auth_headers(world.auth_verifier, "user_maya")

    [change_plan] = home(world)["change_plans"]
    assert change_plan["goal"] == GOAL_SAID
    assert change_plan["practice_name"] == PRACTICE
    assert (change_plan["plan_when"], change_plan["plan_how_often"]) == (
        "every morning",
        "daily",
    )
    assert (change_plan["tries"], change_plan["status"]) == (0, "active")
    response = world.client.delete(
        f"/api/change-plans/{change_plan['id']}", headers=headers
    )

    assert response.status_code == 204
    assert home(world)["change_plans"] == []
    again = world.client.delete(
        f"/api/change-plans/{change_plan['id']}", headers=headers
    )
    assert again.status_code == 404


def test_a_user_cannot_delete_another_users_change_plan(world: World) -> None:
    planned(world, 3)
    [change_plan] = home(world)["change_plans"]
    other = auth_headers(world.auth_verifier, "user_ren")
    world.client.get("/api/me", headers=other)

    response = world.client.delete(
        f"/api/change-plans/{change_plan['id']}", headers=other
    )

    assert response.status_code == 404
    assert len(rows(world, "SELECT * FROM change_plans")) == 1


def test_a_change_plan_stays_when_its_journey_is_deleted(world: World) -> None:
    planned(world, 3)

    with world.engine.begin() as connection:
        connection.execute(text("DELETE FROM journeys WHERE stage = 'act'"))

    change_plan = the_change_plan(world)
    assert (change_plan["goal"], change_plan["journey_id"]) == (GOAL_SAID, None)


def test_admins_see_only_a_count_of_change_plans(world: World) -> None:
    planned(world, 3)

    response = world.client.get(
        "/api/admin/users", headers=owner_headers(world.client, world.auth_verifier)
    )

    assert response.status_code == 200, response.text
    [maya] = [
        row
        for row in response.json()["users"]
        if row["email"] == "user_maya@example.com"
    ]
    assert maya["change_plan_count"] == 1
    assert GOAL_SAID not in response.text


def test_a_missed_last_try_closes_the_step_so_the_review_comes_at_its_time(
    world: World, chat_channel: FakeChatChannel
) -> None:
    [first] = planned(world, 3)
    world.clock.advance(first - world.clock.now())
    take_act_step(world)
    send(world.client, world.chat_model, world.clock, "anyway what's new with you")
    judge_act(world, "brushed_off", outcome=None)

    steps = act_steps(world)
    assert steps["try_and_follow_up"]["status"] == "reached"
    review_at = the_change_plan(world)["review_at"]
    chat_channel.sent.clear()
    world.clock.advance(review_at - world.clock.now())
    world.scheduler.tick()
    [follow_up] = rows(
        world, "SELECT covered FROM journey_follow_ups ORDER BY decided_at DESC LIMIT 1"
    )
    assert follow_up["covered"].startswith("Act, step Review")


def test_a_review_judged_only_reached_keeps_it_open_with_no_result(
    world: World,
) -> None:
    at_review(world)
    send(world.client, world.chat_model, world.clock, "it's been fine")

    judge_act(world, "reached", outcome=None)

    assert the_change_plan(world)["review_result"] is None
    assert act_steps(world)["review"]["status"] == "in_progress"
    assert act_journey(world)["status"] == "active"


def test_an_act_invitation_followed_up_while_struggling_shows_no_stage_lines(
    world: World,
) -> None:
    reflected(world)
    world.clock.advance(timedelta(days=1))
    ask_act_invitation(world)
    world.chat_model.script_understanding(understanding_answer(struggling=True))

    shown = send(world.client, world.chat_model, world.clock, "ugh, awful day")

    assert world.seeded_settings["invitation_lines_start_act"][0] not in shown
    assert world.seeded_settings["invitation_lines_start_reflect"][0] not in shown


def test_with_no_linked_practice_one_is_found_even_when_not_close_in_meaning(
    world: World,
) -> None:
    acting(world)
    publish_practice(
        world, definition="A calm look back at bedtime.", explanation="Rest well."
    )
    at_act_step(world, "pick_a_practice")

    shown = take_act_step(world)

    assert f"{PRACTICE} (practice" in shown
    assert "No practice in the knowledge base fits yet" not in shown
