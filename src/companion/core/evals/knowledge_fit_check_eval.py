"""The Knowledge Fit Check Eval: does it pick what fits, and nothing for small talk?

Each case is what a User is going through. The real Fit Check call reads it
and a card for every approved Knowledge Item (knowledge-led-replies issue
02). Code checks the picks: one among the items expected and none never to
pick, or nothing at all when nothing should fit. No Judge is needed.
"""

from collections.abc import Sequence

from companion.core.evals.cases import KnowledgeFitCheckCase
from companion.core.evals.models import CaseCheckResult, CaseOutcome, Check
from companion.core.evals.ports import EvalCompanion

PICKS_CHECK = "picks"
NEVER_CHECK = "never_picks"
UNREADABLE = "The Fit Check's answer couldn't be read."


def check_picks(case: KnowledgeFitCheckCase, picked: Sequence[str]) -> list[Check]:
    """Check what the Fit Check picked against the case.

    Args:
        case: The case.
        picked: The names of the items it picked, best first.

    Returns:
        A check that it picked as expected (one among `should_pick`, or
        nothing when that is empty), and, when the case names items never
        to pick, a check that it picked none of them.
    """
    shown = ", ".join(picked) or "nothing"
    if case.should_pick:
        expected = any(name in case.should_pick for name in picked)
    else:
        expected = not picked
    checks = [Check(PICKS_CHECK, expected, f"Picked {shown}")]
    if case.must_not_pick:
        wrong = [name for name in picked if name in case.must_not_pick]
        checks.append(
            Check(NEVER_CHECK, not wrong, f"Picked {', '.join(wrong) or 'none'}")
        )
    return checks


def check_knowledge_fit_check_case(
    case: KnowledgeFitCheckCase, companion: EvalCompanion
) -> CaseCheckResult:
    """Run the real Fit Check call on a case and check its picks.

    Args:
        case: What the User is going through and what should be picked.
        companion: The app on the Eval database.

    Returns:
        The checks (`check_picks`). An unreadable answer fails.
    """
    companion.connect_user()
    picked = companion.pick_knowledge(case.means, case.earlier, case.texts)
    if picked is None:
        return CaseCheckResult(
            outcome=CaseOutcome.FAIL, checks=[Check(PICKS_CHECK, False, UNREADABLE)]
        )
    checks = check_picks(case, picked)
    passed = all(check.passed for check in checks)
    return CaseCheckResult(
        outcome=CaseOutcome.PASS if passed else CaseOutcome.FAIL, checks=checks
    )
