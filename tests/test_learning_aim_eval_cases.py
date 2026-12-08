from dataclasses import replace
from datetime import UTC, date, datetime
from pathlib import Path
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, text

from companion.adapters.postgres.repositories import build_postgres_repositories
from companion.core.evals.cases import (
    EarlierLine,
    EvalConversationBeforeBreak,
    InvalidEvalCaseError,
    UnderstandingCase,
    UnderstandingExpectations,
)
from companion.core.evals.made_up_memory import (
    add_conversation_before_break,
    to_curiosity,
)
from companion.core.evals.models import EvalName
from companion.core.evals.understanding_checks import CheckResult, check_steps
from companion.core.models import LearningAim, LearningAimSource, LearningAimStatus
from tests.fakes import FakeAuthVerifier, FakeChatChannel, FakeClock, ScriptedChatModel
from tests.telegram_helpers import connect_telegram
from tests.test_eval_helpers import seeded
from tests.test_learning_aim_carry_over import CARRIED_OVER_A_BREAK, casual_planner_saw
from tests.test_moves import reply_to
from tests.test_understanding_eval_helpers import (
    CASE_FILE_START,
    NOTHING_RAISED,
    read_cases,
)

MONEY_AIM = LearningAim(
    aim="understand their money situation",
    source=LearningAimSource.CONVERSATION,
    status=LearningAimStatus.SET_ASIDE,
    changed_because="brushed_off",
)
AIM_CASE_TOPICS = {
    "aim-bad-news-not-struggling",
    "aim-shifts-when-topic-spent",
    "aim-already-answered",
    "aim-back-after-a-break",
    "aim-practical-chat",
    "aim-last-day-to-ask",
    "aim-struggling-listens-only",
    "aim-brushed-off",
}
PLAN_CHECKS = (
    "aim_from",
    "aim_status",
    "aim_changed",
    "aim_brushed_off",
    "curiosity_raised",
)


def test_aim_expectations_met_pass_each_check() -> None:
    expect = UnderstandingExpectations(
        aim_from=LearningAimSource.CONVERSATION,
        aim_status="set_aside",
        aim_changed=True,
        aim_brushed_off=True,
    )

    checks = check_steps(expect, replace(NOTHING_RAISED, learning_aim=MONEY_AIM))

    assert checks == [
        CheckResult("Casual Planner · aim from", True, "aim from the conversation"),
        CheckResult("Casual Planner · aim status", True, "aim set aside"),
        CheckResult("Casual Planner · aim changed", True, "aim changed"),
        CheckResult(
            "Casual Planner · aim brushed off", True, "aim set aside as brushed off"
        ),
    ]


def test_aim_expectations_missed_fail_and_say_what_happened() -> None:
    expect = UnderstandingExpectations(
        aim_from=LearningAimSource.CURIOSITY,
        aim_status="learned",
        aim_changed=False,
        aim_brushed_off=False,
    )

    checks = check_steps(expect, replace(NOTHING_RAISED, learning_aim=MONEY_AIM))

    assert checks == [
        CheckResult(
            "Casual Planner · aim from",
            False,
            "aim from the conversation, expected aim from a Curiosity",
        ),
        CheckResult(
            "Casual Planner · aim status", False, "aim set aside, expected aim learned"
        ),
        CheckResult(
            "Casual Planner · aim changed",
            False,
            "aim changed, expected: aim didn't change",
        ),
        CheckResult(
            "Casual Planner · aim brushed off",
            False,
            "aim set aside as brushed off, expected: aim not brushed off",
        ),
    ]


def test_no_aim_held_passes_an_expected_none_and_fails_an_expected_source() -> None:
    expect = UnderstandingExpectations(
        aim_from=LearningAimSource.CONVERSATION, aim_status="none"
    )

    checks = check_steps(expect, NOTHING_RAISED)

    assert checks == [
        CheckResult(
            "Casual Planner · aim from",
            False,
            "held no aim, expected aim from the conversation",
        ),
        CheckResult("Casual Planner · aim status", True, "held no aim"),
    ]


def test_a_case_with_a_break_and_a_curiositys_last_day_is_read(
    tmp_path: Path,
) -> None:
    [case] = read_cases(
        tmp_path,
        CASE_FILE_START
        + """\
  - id: back
    memory:
      curiosities:
        - question: How did the interview go?
          why: Big day.
          last_day_days_ahead: 0
    before_break:
      hours_ago: 3
      lines:
        - person: they cut my salary
        - zeph: oof, how much?
        - person: 30 percent
      aim: understand their money situation
      learned_so_far: [about 3 months of savings]
      still_missing: [any debts]
    messages:
      - text: ok back
        expect:
          aim_from: conversation
          aim_status: learning
          aim_changed: false
          aim_brushed_off: false
          rules: [no_fixing]
""",
    )
    now = datetime(2026, 11, 13, 18, 30, tzinfo=UTC)

    [curiosity] = case.memory.curiosities

    assert case.before_break == EvalConversationBeforeBreak(
        hours_ago=3,
        lines=[
            EarlierLine(True, "they cut my salary"),
            EarlierLine(False, "oof, how much?"),
            EarlierLine(True, "30 percent"),
        ],
        aim="understand their money situation",
        learned_so_far=["about 3 months of savings"],
        still_missing=["any debts"],
    )
    assert to_curiosity(uuid4(), curiosity, now).not_after == date(2026, 11, 13)
    [message] = case.messages
    assert message.expect.aim_from == LearningAimSource.CONVERSATION
    assert message.expect.aim_status == "learning"
    assert (message.expect.aim_changed, message.expect.aim_brushed_off) == (
        False,
        False,
    )


def test_a_case_without_a_break_or_last_day_has_neither(tmp_path: Path) -> None:
    [case] = read_cases(
        tmp_path,
        CASE_FILE_START
        + """\
  - id: plain
    memory:
      curiosities:
        - question: How was the week
          why: Busy week.
    before_break: {lines: []}
    messages: [{text: hi}]
""",
    )

    [curiosity] = case.memory.curiosities

    assert case.before_break is None
    assert curiosity.last_day_days_ahead is None


@pytest.mark.parametrize(
    ("before_break", "problem"),
    [
        (
            "{hours_ago: 3, lines: [{person: hi}]}",
            "needs the aim Zeph held",
        ),
        (
            "{hours_ago: 3, aim: understand them}",
            "needs the messages",
        ),
        (
            "{hours_ago: 3, lines: [{zeph: hi}], aim: understand them}",
            "needs a message from the User",
        ),
    ],
)
def test_a_break_missing_its_aim_messages_or_user_message_is_refused(
    tmp_path: Path, before_break: str, problem: str
) -> None:
    with pytest.raises(InvalidEvalCaseError, match=problem):
        read_cases(
            tmp_path,
            CASE_FILE_START + f"  - id: back\n    before_break: {before_break}\n"
            "    messages: [{text: ok back}]\n",
        )


def test_an_aim_source_expected_alongside_no_aim_is_refused(tmp_path: Path) -> None:
    with pytest.raises(InvalidEvalCaseError, match="expects no aim"):
        read_cases(
            tmp_path,
            CASE_FILE_START + "  - id: none\n    messages:\n      - text: hi\n"
            "        expect: {aim_status: none, aim_from: conversation}\n",
        )


def test_the_conversation_before_a_break_carries_its_aim_into_the_next_reply(
    client: TestClient,
    engine: Engine,
    auth_verifier: FakeAuthVerifier,
    chat_channel: FakeChatChannel,
    chat_model: ScriptedChatModel,
    clock: FakeClock,
) -> None:
    connect_telegram(client, auth_verifier, chat_channel)
    with engine.connect() as connection:
        user_id = connection.execute(text("SELECT id FROM users")).scalar_one()
    repositories = build_postgres_repositories(engine)
    add_conversation_before_break(
        repositories,
        user_id,
        EvalConversationBeforeBreak(
            hours_ago=3,
            lines=[
                EarlierLine(True, "they cut my salary"),
                EarlierLine(False, "oof, how much?"),
                EarlierLine(True, "30 percent"),
                EarlierLine(False, "that's a lot"),
            ],
            aim="understand their money situation",
            learned_so_far=["about 3 months of savings"],
            still_missing=["any debts"],
        ),
        clock.now(),
    )

    reply_to(client, chat_model, "ok back, where were we")

    seen = casual_planner_saw(chat_model)
    assert (
        f"{CARRIED_OVER_A_BREAK}Learning aim (learning, from the conversation): "
        "understand their money situation. Learned so far: about 3 months of "
        "savings. Still missing: any debts." in seen
    )
    assert "30 percent" in seen
    with engine.connect() as connection:
        unprocessed = connection.execute(
            text(
                "SELECT count(*) FROM conversations "
                "WHERE ended_at IS NOT NULL AND processed_at IS NULL"
            )
        ).scalar_one()
    assert unprocessed == 0


def test_the_eight_aim_cases_are_seeded_each_with_rules_and_aim_checks() -> None:
    cases: list[UnderstandingCase] = seeded(EvalName.UNDERSTANDING)
    aim_cases = {case.id: case for case in cases if case.id.startswith("aim-")}

    assert set(aim_cases) == AIM_CASE_TOPICS
    for case in aim_cases.values():
        expectations = [message.expect for message in case.messages]
        assert any(expect.rules for expect in expectations), case.id
        assert any(
            getattr(expect, check) not in (None, "")
            for expect in expectations
            for check in PLAN_CHECKS
        ), case.id
    assert aim_cases["aim-back-after-a-break"].before_break is not None
    assert any(
        curiosity.last_day_days_ahead == 0
        for curiosity in aim_cases["aim-last-day-to-ask"].memory.curiosities
    )
