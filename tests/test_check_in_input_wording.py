from datetime import UTC, datetime
from uuid import uuid4

import pytest

from companion.core.check_ins import (
    BLOCKED_SKIP_REASON,
    FOLLOW_UP_SKIP_REASON,
    RecentCheckIn,
    describe_not_sent,
    describe_recent_check_ins,
)
from companion.core.models import (
    DAILY_LIMIT_SKIP_REASON,
    CheckIn,
    CheckInOutcome,
    CheckInStatus,
)

SINGAPORE = "Asia/Singapore"
MORNING_SGT = datetime(2026, 12, 10, 23, 30, tzinfo=UTC)


def check_in(
    outcome: CheckInOutcome,
    status: CheckInStatus,
    skip_reason: str | None = None,
    kind_name: str | None = None,
) -> RecentCheckIn:
    """A Check-in decided at 07:30 on 11 Dec 2026, Singapore time."""
    return RecentCheckIn(
        check_in=CheckIn(
            id=uuid4(),
            user_id=uuid4(),
            outcome=outcome,
            decided_at=MORNING_SGT,
            kind_name=kind_name,
            skip_reason=skip_reason,
        ),
        status=status,
    )


@pytest.mark.parametrize(
    ("skip_reason", "reads"),
    [
        (DAILY_LIMIT_SKIP_REASON, "Zeph didn't send one (daily limit reached)"),
        (
            FOLLOW_UP_SKIP_REASON.format(hours=4),
            "Zeph didn't send one (a Journey Follow-up went out)",
        ),
        (BLOCKED_SKIP_REASON, "Zeph didn't send one (they blocked Zeph on Telegram)"),
        (
            "They said they were busy all day",
            "Zeph didn't send one (They said they were busy all day)",
        ),
        (None, "Zeph didn't send one"),
        ("", "Zeph didn't send one"),
    ],
)
def test_a_check_in_zeph_chose_not_to_send_says_so_with_its_reason(
    skip_reason: str | None, reads: str
) -> None:
    assert describe_not_sent(skip_reason) == reads


def test_the_check_in_model_never_reads_a_bare_skipped() -> None:
    recent = [
        check_in(
            CheckInOutcome.SKIPPED, CheckInStatus.SKIPPED, DAILY_LIMIT_SKIP_REASON
        ),
        check_in(
            CheckInOutcome.SENT, CheckInStatus.NO_REPLY, kind_name="A simple hello"
        ),
        check_in(CheckInOutcome.SENT, CheckInStatus.REPLIED, kind_name="A follow-up"),
    ]

    lines = describe_recent_check_ins(recent, SINGAPORE).splitlines()

    assert lines[0].endswith(": Zeph didn't send one (daily limit reached)")
    assert lines[1].endswith(": A simple hello, no reply")
    assert lines[2].endswith(": A follow-up, replied")
    assert all("skipped" not in line for line in lines)
    assert all(line.startswith("- 11 Dec 2026: ") for line in lines)
