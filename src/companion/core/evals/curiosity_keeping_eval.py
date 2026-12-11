"""The Curiosity keeping Eval: the real keeping call alone on one Conversation.

Each case is a made-up Conversation that has ended, for a User with nothing
remembered yet, with the date and time each message was sent on the User's
own clock. It is written the way the Conversation-end step writes it for
the keeping model, and the model call runs alone on that. No Judge: code
reads the answer as the step does and checks whether a Promised Topic came
out, and the date and time it is raised from.
"""

import json
from collections.abc import Sequence
from dataclasses import replace
from datetime import datetime
from typing import Any
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

from companion.core.curiosities import (
    CuriosityKeepingContext,
    describe_curiosities_to_keep,
    describe_life_areas_to_target,
    format_date,
    plan_curiosity_changes,
)
from companion.core.evals.cases import CuriosityKeepingCase
from companion.core.evals.models import CaseCheckResult, CaseOutcome, Check
from companion.core.evals.ports import EvalCompanion
from companion.core.evals.understanding_eval import transcript_line
from companion.core.life_map import list_life_areas, whole_life_map
from companion.core.life_threads import incoming_messages
from companion.core.models import (
    ConversationMessage,
    Curiosity,
    CuriosityChanges,
    MessageDirection,
    MessageKind,
    PlatformSettings,
    UserSnapshot,
)
from companion.core.platform_settings import CURIOSITY_ASK_BY, CURIOSITY_WAIT_AGAIN
from companion.core.ports import Repositories
from companion.core.promised_topics import wall_clock

PROMISED_CHECK = "A Promised Topic is kept"
NOT_PROMISED_CHECK = "No Promised Topic is kept"
NEXT_CHAT = "the next chat"
UNREADABLE = "The step gave no readable answer."
NO_UNMADE_NEXT_MOVE = "None."


def case_messages(case: CuriosityKeepingCase) -> list[ConversationMessage]:
    """Make the case's messages, each sent when the User's own clock read its time.

    Args:
        case: The case.

    Returns:
        The messages of one made-up Conversation, oldest first.
    """
    conversation_id = uuid4()
    zone = ZoneInfo(case.time_zone)
    return [
        ConversationMessage(
            id=uuid4(),
            conversation_id=conversation_id,
            direction=(
                MessageDirection.INCOMING
                if message.from_person
                else MessageDirection.OUTGOING
            ),
            kind=MessageKind.TEXT,
            content=message.text,
            sent_at=message.sent_at.replace(tzinfo=zone),
        )
        for message in case.messages
    ]


def keeping_context(
    case: CuriosityKeepingCase,
    user_id: UUID,
    messages: Sequence[ConversationMessage],
    settings: PlatformSettings,
) -> CuriosityKeepingContext:
    """Build what the keeping model's answer is checked against, for a new User.

    Args:
        case: The case.
        user_id: The made-up User.
        messages: The case's messages (`case_messages`).
        settings: The Eval database's Platform Settings.

    Returns:
        The context of a User with no Memory Items, Life Threads, Curiosities
        or Learning Aims, whose Conversation ended at their last message:
        today is that message's date on their own clock.
    """
    last_incoming = incoming_messages(list(messages))[-1]
    said_at = wall_clock(last_incoming.sent_at, case.time_zone)
    return CuriosityKeepingContext(
        user_id=user_id,
        now=last_incoming.sent_at,
        today=said_at.date(),
        ask_by_days=settings.get(CURIOSITY_ASK_BY),
        wait_again=settings.get(CURIOSITY_WAIT_AGAIN),
        known={},
        raised_here=set(),
        items={},
        threads={},
        said_at=said_at,
    )


def describe_case(
    case: CuriosityKeepingCase,
    context: CuriosityKeepingContext,
    messages: Sequence[ConversationMessage],
    snapshot: UserSnapshot,
    repositories: Repositories,
) -> str:
    """Write the case as the Conversation-end step writes what the model is given.

    Args:
        case: The case.
        context: What the answer is checked against (`keeping_context`).
        messages: The case's messages (`case_messages`).
        snapshot: The made-up User, as a Conversation-end step reads them.
        repositories: Where Memory Categories and life areas are stored.

    Returns:
        The keeping model's input for a User in the case's time zone on the
        day of their last message: nothing remembered, no Threads,
        Curiosities or Learning Aims, the life areas a new Curiosity may
        target and the Conversation with its times.
    """
    local_now = context.now.astimezone(ZoneInfo(case.time_zone))
    user_there = replace(
        snapshot,
        user=replace(snapshot.user, time_zone=case.time_zone),
        local_now=local_now,
        today=context.today,
    )
    life_map = whole_life_map([], context.user_id, context.now)
    return describe_curiosities_to_keep(
        context,
        {
            category.id: category.name
            for category in repositories.memory_categories.list_all()
        },
        [],
        NO_UNMADE_NEXT_MOVE,
        list(messages),
        user_there,
        targets=describe_life_areas_to_target(list_life_areas(repositories), life_map),
    )


def promised_topics(changes: CuriosityChanges) -> list[Curiosity]:
    """List the Curiosities that came out as a Promised Topic.

    Args:
        changes: The changes the keeping step would save.

    Returns:
        The new, changed and judged Curiosities marked promised.
    """
    return [
        curiosity
        for curiosity in [*changes.added, *changes.updated, *changes.judged]
        if curiosity.promised
    ]


def describe_raise_from(raise_from: datetime | None) -> str:
    """Write when a Promised Topic is raised from.

    Args:
        raise_from: The date and time, on the User's own clock; None for the
            next chat.

    Returns:
        E.g. "11 Dec 2026 09:00" or "the next chat".
    """
    if raise_from is None:
        return NEXT_CHAT
    return f"{format_date(raise_from.date())} {raise_from:%H:%M}"


def check_promised(case: CuriosityKeepingCase, promised: Sequence[Curiosity]) -> Check:
    """Check a Promised Topic came out, or none did, as the case expects.

    Args:
        case: The case.
        promised: The Curiosities that came out as a Promised Topic.

    Returns:
        The check, naming each Promised Topic kept.
    """
    detail = (
        "Kept: " + " | ".join(curiosity.question for curiosity in promised)
        if promised
        else "None kept."
    )
    if case.expect_promised:
        return Check(PROMISED_CHECK, bool(promised), detail)
    return Check(NOT_PROMISED_CHECK, not promised, detail)


def check_raise_from(
    case: CuriosityKeepingCase, promised: Sequence[Curiosity]
) -> Check:
    """Check the Promised Topic is raised from the date and time expected.

    Args:
        case: The case; it expects a Promised Topic.
        promised: The Curiosities that came out as a Promised Topic.

    Returns:
        A check passed when there is one and every one is raised from the
        expected time, the next chat when the case names none.
    """
    given = [curiosity.raise_from for curiosity in promised]
    detail = (
        "Raised from " + " | ".join(describe_raise_from(moment) for moment in given)
        if given
        else "None kept."
    )
    return Check(
        f"It is raised from {describe_raise_from(case.expect_raise_from)}",
        bool(given) and all(moment == case.expect_raise_from for moment in given),
        detail,
    )


def failed_case_notes(
    case: CuriosityKeepingCase, entries: Sequence[Any] | None
) -> list[str]:
    """Write what a failed case shows: the Conversation and the step's answer.

    Args:
        case: The case.
        entries: The Curiosities the step wrote; None if unreadable.

    Returns:
        Each message with its time, then each Curiosity as written.
    """
    return [
        *(
            f"[{message.sent_at:%Y-%m-%d %H:%M}] "
            f"{transcript_line(message.from_person, message.text)}"
            for message in case.messages
        ),
        "",
        "It wrote:",
        *(f"- {json.dumps(entry, ensure_ascii=False)}" for entry in entries or []),
    ]


def check_curiosity_keeping_case(
    case: CuriosityKeepingCase, companion: EvalCompanion
) -> CaseCheckResult:
    """Run the real Curiosity keeping call on a made-up Conversation and check it.

    Args:
        case: The made-up Conversation and the Promised Topic expected.
        companion: The app on the Eval database.

    Returns:
        A check that a Promised Topic came out, or none did; when one is
        expected, also a check of the date and time it is raised from. An
        unreadable answer fails. A failed case notes the Conversation and
        what the step wrote.
    """
    user_id = companion.connect_user()
    repositories = companion.repositories
    messages = case_messages(case)
    context = keeping_context(
        case, user_id, messages, repositories.platform_settings.load()
    )
    entries = companion.ask_curiosity_keeping(
        lambda snapshot: describe_case(case, context, messages, snapshot, repositories)
    )
    if entries is None:
        name = PROMISED_CHECK if case.expect_promised else NOT_PROMISED_CHECK
        checks = [Check(name, False, UNREADABLE)]
    else:
        promised = promised_topics(plan_curiosity_changes(entries, context))
        checks = [check_promised(case, promised)]
        if case.expect_promised:
            checks.append(check_raise_from(case, promised))
    passed = all(check.passed for check in checks)
    return CaseCheckResult(
        outcome=CaseOutcome.PASS if passed else CaseOutcome.FAIL,
        checks=checks,
        notes=[] if passed else failed_case_notes(case, entries),
    )
