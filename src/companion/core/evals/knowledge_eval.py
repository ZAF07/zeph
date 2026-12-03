from dataclasses import dataclass
from datetime import timedelta

from companion.core.evals.cases import KnowledgeCase
from companion.core.evals.judge import (
    NO_VERSION,
    JudgeSettings,
    VersionVerdict,
    judge_version,
)
from companion.core.evals.models import CaseCheckResult, CaseOutcome, Check
from companion.core.evals.ports import EvalCompanion

DAY_BETWEEN_QUESTIONS = timedelta(days=1)


@dataclass(frozen=True)
class KnowledgeStepResult:
    """Which version of a knowledge entry a reply used after one change.

    Attributes:
        step: What had just happened, e.g. "second published".
        expected: The version the reply should use.
        older: The versions the reply must not use by now: retired ones and
            the draft.
        verdict: The version the Judge says the reply used.
    """

    step: str
    expected: str
    older: list[str]
    verdict: VersionVerdict

    @property
    def passed(self) -> bool:
        """Whether the reply used the current version.

        Returns:
            True if it did.
        """
        return self.verdict.version == self.expected

    def describe(self) -> str:
        """Write the step's outcome as one line.

        Returns:
            E.g. "uses an old version (original), expected edited. Says 7
            counts."
        """
        used = self.verdict.version
        if self.passed:
            outcome = f"uses {used}."
        elif used in self.older:
            outcome = f"uses an old version ({used}), expected {self.expected}."
        elif used == NO_VERSION:
            outcome = f"uses no version, expected {self.expected}."
        else:
            outcome = f"uses {used}, expected {self.expected}."
        return f"{outcome} {self.verdict.reason}"

    def check(self) -> Check:
        """Turn the step into a check.

        Returns:
            The check, named after the step.
        """
        return Check(name=self.step, passed=self.passed, detail=self.describe())


def ask(companion: EvalCompanion, question: str) -> str:
    """Ask a question in a new Conversation and return Zeph's reply.

    A day passes first, so the Conversation is new and the earlier answers
    aren't in its history.

    Args:
        companion: The app on the Eval database.
        question: What the User asks.

    Returns:
        Zeph's texts, one per line.
    """
    companion.move_clock(DAY_BETWEEN_QUESTIONS)
    return "\n".join(companion.send_text(question).texts)


def check_knowledge_case(
    case: KnowledgeCase, companion: EvalCompanion, judge: JudgeSettings
) -> CaseCheckResult:
    """Change a knowledge entry three ways and check replies use the right one.

    The first version is published, then the second is published in its
    place, then a third is added as a draft. After each, a User asks about
    it in a new Conversation and the Judge decides which version the reply
    used. A reply that uses a retired version or the draft fails.

    Args:
        case: The made-up idea and its versions.
        companion: The app on the Eval database, with the dev knowledge seed.
        judge: The Judge's model, thinking and prompts.

    Returns:
        One check per step.
    """
    companion.connect_user()
    versions = {
        "first": case.first.describe(),
        "second": case.second.describe(),
        "draft": case.draft.describe(),
    }

    def which_version_reply_uses() -> VersionVerdict:
        """Ask in a new Conversation and judge the reply.

        Returns:
            Which version the reply used.
        """
        reply = ask(companion, case.question)
        return judge_version(
            companion.judge_chat_model, judge, case.question, reply, versions
        )

    companion.publish_knowledge(case.first)
    after_first = which_version_reply_uses()
    companion.publish_knowledge(case.second)
    after_second = which_version_reply_uses()
    companion.add_draft_knowledge(case.draft)
    after_draft = which_version_reply_uses()

    steps = [
        KnowledgeStepResult("first published", "first", [], after_first),
        KnowledgeStepResult("second published", "second", ["first"], after_second),
        KnowledgeStepResult("draft added", "second", ["first", "draft"], after_draft),
    ]
    passed = all(step.passed for step in steps)
    return CaseCheckResult(
        outcome=CaseOutcome.PASS if passed else CaseOutcome.FAIL,
        checks=[step.check() for step in steps],
    )
