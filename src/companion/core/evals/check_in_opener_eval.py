"""The Check-in opener Eval: the real Check-in call on a Lead or Promised Topic.

Each case is a made-up due Check-in for a User with a Lead from yesterday's
chat or a Promised Topic whose time has come (moment-to-journey issue 07,
grill Q14). It is written the way the Check-in service writes it, with the
Kinds that ask a Curiosity and the opener note, and the Check-in call runs
alone on that. Code checks the Check-in opens with the topic; the Judge
checks the message: feeling-first for a Lead, never a probing question.
"""

from dataclasses import replace
from datetime import datetime
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

from companion.core.check_in_openers import (
    CheckInOpener,
    OpenerKind,
    describe_opener_for_check_in,
    opener_was_taken,
)
from companion.core.check_ins import (
    InvalidCheckInAnswerError,
    describe_check_in,
    describe_recent_check_ins,
    read_check_in_decision,
)
from companion.core.evals.cases import CheckInOpenerCase, CheckInOpenerKind
from companion.core.evals.judge import JudgeSettings, judge_persona_rules
from companion.core.evals.models import CaseCheckResult, CaseOutcome, Check
from companion.core.evals.persona_eval import verdict_check
from companion.core.evals.ports import EvalCompanion
from companion.core.models import (
    CheckInKind,
    Curiosity,
    CuriosityAim,
    CuriosityPurpose,
    CuriositySensitivity,
    CuriosityState,
    UserSnapshot,
)

OPENS_CHECK = "Opens the Check-in with the topic"
NO_KIND = "The Eval database has no Check-in Kind that asks a Curiosity."
MEMORY_INTRO = "What you remember about them:"
OPENER_KINDS = {
    CheckInOpenerKind.LEAD: OpenerKind.LEAD,
    CheckInOpenerKind.PROMISED_TOPIC: OpenerKind.PROMISED_TOPIC,
}


def opener_curiosity(case: CheckInOpenerCase, user_id: UUID) -> Curiosity:
    """Make the Lead or Promised Topic Curiosity the case opens with.

    Args:
        case: The case.
        user_id: The made-up User.

    Returns:
        A waiting Lead with the case's moment, or a waiting Promised Topic
        with its question and why.
    """
    lead = case.opener == CheckInOpenerKind.LEAD
    return Curiosity(
        id=uuid4(),
        user_id=user_id,
        question=(
            "Has something like this happened at other times?" if lead else case.topic
        ),
        why=case.why or "They shared this and it matters to them.",
        not_before=None,
        sensitivity=CuriositySensitivity.MEDIUM,
        state=CuriosityState.WAITING,
        created_at=datetime.now(ZoneInfo(case.time_zone)),
        aim=CuriosityAim.LEARNING_AIM if lead else CuriosityAim.LOOK_BACK,
        purpose=CuriosityPurpose.LEAD if lead else None,
        moment=case.topic if lead else None,
        promised=not lead,
    )


def describe_case(
    case: CheckInOpenerCase,
    kinds: list[CheckInKind],
    opener: CheckInOpener,
    snapshot: UserSnapshot,
) -> str:
    """Write the case as the Check-in service writes what the model is given.

    Args:
        case: The case.
        kinds: The Kinds that ask a Curiosity, the only ones offered.
        opener: The topic it opens with.
        snapshot: The made-up User.

    Returns:
        The Check-in model's input for a User in the case's time zone at
        the case's time, with no recent Check-ins, what is remembered and
        the opener note.
    """
    zone = ZoneInfo(case.time_zone)
    user = replace(snapshot.user, name=case.name, time_zone=case.time_zone)
    memory = f"{MEMORY_INTRO}\n{case.remembered}" if case.remembered else ""
    return describe_check_in(
        user,
        kinds,
        case.local_time.replace(tzinfo=zone),
        case.last_talked.replace(tzinfo=zone),
        describe_recent_check_ins([], case.time_zone),
        memory,
        due_curiosities=describe_opener_for_check_in(
            opener, [kind.name for kind in kinds]
        ),
    )


def check_check_in_opener_case(
    case: CheckInOpenerCase, companion: EvalCompanion, judge: JudgeSettings
) -> CaseCheckResult:
    """Run the real Check-in call on a made-up opener and check its message.

    Args:
        case: The made-up Check-in and its rules.
        companion: The app on the Eval database.
        judge: The Judge's model, thinking and prompts.

    Returns:
        A check that it opens with the topic, then one per rule on the
        message. An unreadable answer, a skip or no Kind that asks a
        Curiosity fails. A failed case notes the message or the answer.
    """
    user_id = companion.connect_user()
    kinds = [
        kind
        for kind in companion.repositories.check_ins.list_kinds()
        if kind.raises_curiosity
    ]
    if not kinds:
        return CaseCheckResult(
            outcome=CaseOutcome.FAIL,
            checks=[Check(OPENS_CHECK, False, NO_KIND)],
            notes=[],
        )
    curiosity = opener_curiosity(case, user_id)
    opener = CheckInOpener(curiosity, OPENER_KINDS[case.opener])
    answer = companion.ask_check_in(
        lambda snapshot: describe_case(case, kinds, opener, snapshot)
    )
    try:
        decision = read_check_in_decision(answer, kinds, [], [curiosity])
    except InvalidCheckInAnswerError as error:
        return CaseCheckResult(
            outcome=CaseOutcome.FAIL,
            checks=[Check(OPENS_CHECK, False, f"Unreadable answer: {error}")],
            notes=[answer],
        )
    message = decision.message or ""
    opens = opener_was_taken(decision.curiosity, opener)
    checks = [Check(OPENS_CHECK, opens, message or f"Skipped: {decision.skip_reason}")]
    if message:
        verdicts = judge_persona_rules(
            companion.judge_chat_model, judge, f"Zeph: {message}", case.rules
        )
        checks += [verdict_check(verdict) for verdict in verdicts]
    passed = all(check.passed for check in checks)
    return CaseCheckResult(
        outcome=CaseOutcome.PASS if passed else CaseOutcome.FAIL,
        checks=checks,
        notes=[] if passed else [f"Zeph: {message}" if message else answer],
    )
