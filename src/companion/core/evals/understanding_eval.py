import re
from collections.abc import Sequence
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta
from typing import Any
from uuid import UUID

from companion.core.change_plan_rules import new_change_plan
from companion.core.evals.cases import (
    EvalMemory,
    UnderstandingCase,
    UnderstandingMessage,
)
from companion.core.evals.judge import JudgeSettings, judge_persona_rules
from companion.core.evals.made_up_memory import (
    add_conversation_before_break,
    give_made_up_memory,
    open_conversation_with,
)
from companion.core.evals.models import (
    CaseCheckResult,
    CaseOutcome,
    CaseStoppedError,
    Check,
    StopCheck,
)
from companion.core.evals.persona_eval import verdict_check
from companion.core.evals.ports import EvalCompanion
from companion.core.evals.understanding_checks import (
    CheckResult,
    ObservedUnderstanding,
    check_steps,
)
from companion.core.journey_rules import practices_now_journey
from companion.core.models import (
    CasualPlan,
    CheckInFrequency,
    KnowledgeLinkKind,
    ModelCall,
    ModelStep,
    Tier,
    Understanding,
)
from companion.core.ports import ChatModel, Repositories

TRACES_READ_AT_MOST = 200
CHECK_IN_DUE_FOR = timedelta(hours=1)
KNOWLEDGE_ENTRY_NAME = re.compile(
    r"^(.+?) \((?:\w+, )?knowledge version ", re.MULTILINE
)


def calls_in_new_traces(
    repositories: Repositories, user_id: UUID, seen_trace_ids: set[UUID]
) -> list[ModelCall]:
    """Read the User's model calls in traces not seen before, and mark them seen.

    Args:
        repositories: Where the Model Call Log is stored.
        user_id: The User's ID.
        seen_trace_ids: The traces already read; new ones are added.

    Returns:
        The calls in the new traces.
    """
    overviews = repositories.model_calls.list_traces(
        user_id=user_id,
        since=None,
        step=None,
        errors_only=False,
        limit=TRACES_READ_AT_MOST,
    )
    calls: list[ModelCall] = []
    for overview in overviews:
        if overview.trace.id in seen_trace_ids:
            continue
        seen_trace_ids.add(overview.trace.id)
        details = repositories.model_calls.get_trace(overview.trace.id)
        if details is not None:
            calls += details.calls
    return calls


def knowledge_in_reply(calls: Sequence[ModelCall]) -> list[str]:
    """List the knowledge entries that reached the reply.

    Args:
        calls: The Message's model calls.

    Returns:
        Their names, each once, as the reply's instructions name them.
    """
    instructions = "\n".join(
        call.content.instructions
        for call in calls
        if call.step == ModelStep.REPLY and call.content
    )
    return list(dict.fromkeys(KNOWLEDGE_ENTRY_NAME.findall(instructions)))


def history_text(call: ModelCall | None) -> str:
    """Write what a logged model call was given, as one text.

    Args:
        call: The call; None if none was logged.

    Returns:
        Its history lines; "" when it has no content kept.
    """
    if call is None or call.content is None:
        return ""
    return "\n".join(line.text for line in call.content.history)


def describe_what_was_done(
    understanding: Understanding,
    casual_plan: CasualPlan,
    casual_planner_input: str,
    calls: Sequence[ModelCall],
) -> ObservedUnderstanding:
    """Describe what a saved Understanding, Casual Plan and the reply did.

    Args:
        understanding: The Message's saved Understanding.
        casual_plan: The Message's saved Casual Plan.
        casual_planner_input: What the Casual Planner model was given.
        calls: The Message's model calls.

    Returns:
        What they did.
    """
    understanding_form = understanding.form
    form = casual_plan.form
    read_formed = bool(form.read.strip())
    return ObservedUnderstanding(
        need=casual_plan.need,
        casual_planner_input=casual_planner_input,
        raised_threads=[item.title for item in form.bring_up],
        raised_curiosities=len(form.curiosities),
        asked_why=casual_plan.asked_why,
        knowledge_entries=(
            [chosen.name for chosen in form.knowledge.entries] if form.knowledge else []
        ),
        knowledge_in_reply=knowledge_in_reply(calls),
        woven_in=form.check_in is not None,
        lead_move=casual_plan.lead_move,
        support_move=casual_plan.support_move,
        next_move=casual_plan.next_move,
        struggling=understanding_form.struggling,
        cause_known=understanding_form.cause_known,
        looked_up_past=bool(understanding_form.look_up_past),
        feelings_said=bool(understanding_form.feelings.said.strip()),
        wants_said=bool(understanding_form.wants.said.strip()),
        read_formed=read_formed,
        read_said=read_formed and form.say_read,
        learning_aim=form.learning_aim,
        formulation_said=bool(form.formulations_said),
    )


def make_check_in_due(repositories: Repositories, user_id: UUID, now: datetime) -> None:
    """Turn the made-up User's Check-ins on, with one due an hour ago.

    Args:
        repositories: Where Users are stored.
        user_id: The User's ID.
        now: The case's time.

    Raises:
        ValueError: If the made-up User isn't there.
    """
    user = repositories.users.get(user_id)
    if user is None:
        raise ValueError("The made-up User is missing")
    repositories.users.update(
        replace(
            user,
            check_ins=replace(
                user.check_ins,
                enabled=True,
                frequency=CheckInFrequency.MOST_DAYS,
                next_due_at=now - CHECK_IN_DUE_FOR,
            ),
        )
    )


def full_content_check(calls: Sequence[ModelCall]) -> CheckResult:
    """Check every model call for the Message kept its full content.

    Args:
        calls: The Message's model calls.

    Returns:
        The check's outcome.
    """
    without = [call.step.value for call in calls if call.content is None]
    if without:
        return CheckResult(
            "full content", False, f"no content kept for {', '.join(without)}"
        )
    return CheckResult("full content", True, f"kept for all {len(calls)} model calls")


def transcript_line(from_person: bool, text: str) -> str:
    """Write one message as a line of the Judge's transcript.

    Args:
        from_person: True if the person sent it; False if Zeph did.
        text: What it says.

    Returns:
        E.g. "Person: hey".
    """
    return f"{'Person' if from_person else 'Zeph'}: {text}"


def send_and_collect_lines(companion: EvalCompanion, text: str) -> list[str]:
    """Send one Message and write it and Zeph's replies as transcript lines.

    Args:
        companion: The app on the Eval database.
        text: What the person sends.

    Returns:
        The Message's transcript line, then one per reply text.
    """
    replies = companion.send_text(text)
    return [
        transcript_line(True, text),
        *(transcript_line(False, reply) for reply in replies.texts),
    ]


@dataclass(frozen=True)
class CheckedMessage:
    """One Message's checks, and what to note if it failed.

    Attributes:
        text: What the person sent.
        checks: Each check on its Understanding, then each Judge rule.
        call: Its Understanding call's time and tokens; None if no call was
            logged, which fails the Message.
        failure_details: What the Understanding was given and answered;
            empty when the Message passed.
    """

    text: str
    checks: list[Check]
    call: dict[str, int] | None
    failure_details: list[str] = field(default_factory=list)

    @property
    def passed(self) -> bool:
        """Whether its Understanding call was logged and every check passed.

        Returns:
            True if it did.
        """
        return self.call is not None and all(check.passed for check in self.checks)


def check_message(
    case: UnderstandingCase,
    message: UnderstandingMessage,
    calls: Sequence[ModelCall],
    understanding: Understanding | None,
    casual_plan: CasualPlan | None,
    transcript: str,
    judge_chat_model: ChatModel,
    judge: JudgeSettings,
) -> CheckedMessage:
    """Check one Message's Understanding, Recall and Casual Plan, and judge the reply.

    Each check is marked with the step that owns it (see `check_steps`).

    Args:
        case: The case, for its rules.
        message: The Message and what it should do.
        calls: Its model calls, from the Model Call Log.
        understanding: Its saved Understanding; None if none was saved.
        casual_plan: Its saved Casual Plan; None if none was saved.
        transcript: The Conversation so far, for the Judge.
        judge_chat_model: The model that judges.
        judge: The Judge's model, thinking and prompts.

    Returns:
        Its checks; a Message with no logged Understanding call fails.
    """
    understanding_calls = [
        call for call in calls if call.step == ModelStep.UNDERSTANDING
    ]
    casual_planner_calls = [
        call for call in calls if call.step == ModelStep.CASUAL_PLANNER
    ]
    if not understanding_calls or understanding is None or casual_plan is None:
        return CheckedMessage(message.text, [], None)
    understanding_call = understanding_calls[-1]
    casual_planner_call = casual_planner_calls[-1] if casual_planner_calls else None
    casual_planner_input = history_text(casual_planner_call)
    results = check_steps(
        message.expect,
        describe_what_was_done(understanding, casual_plan, casual_planner_input, calls),
    )
    results.append(full_content_check(calls))
    rules = {rule: case.rules[rule] for rule in message.expect.rules}
    verdicts = (
        judge_persona_rules(judge_chat_model, judge, transcript, rules) if rules else []
    )
    checks = [
        *(
            Check(result.name, result.passed, result.detail, group=message.text)
            for result in results
        ),
        *(verdict_check(verdict, group=message.text) for verdict in verdicts),
    ]
    checked = CheckedMessage(
        message.text,
        checks,
        {
            "duration_ms": understanding_call.duration_ms,
            "tokens_in": understanding_call.tokens_in,
            "tokens_out": understanding_call.tokens_out,
        },
    )
    if checked.passed:
        return checked
    return CheckedMessage(
        checked.text,
        checked.checks,
        checked.call,
        [
            f"The Understanding of “{message.text}” was given:",
            history_text(understanding_call),
            "It answered:",
            answer_text(understanding_call),
            "The Casual Planner was given:",
            casual_planner_input,
            "It answered:",
            answer_text(casual_planner_call),
            "",
        ],
    )


def answer_text(call: ModelCall | None) -> str:
    """Write what a logged model call answered.

    Args:
        call: The call; None if none was logged.

    Returns:
        Its answer; a note when no content was kept.
    """
    if call is None or call.content is None:
        return "(no content kept)"
    return call.content.response


def latest_understanding(
    repositories: Repositories, user_id: UUID
) -> Understanding | None:
    """Read the newest Understanding in the User's latest Conversation.

    Args:
        repositories: Where Conversations and Understandings are stored.
        user_id: The User's ID.

    Returns:
        The Understanding; None if there is none.
    """
    conversation = repositories.conversations.get_latest_for_user(user_id)
    if conversation is None:
        return None
    understandings = repositories.understandings.list_for_conversation(conversation.id)
    return understandings[-1] if understandings else None


def latest_casual_plan(repositories: Repositories, user_id: UUID) -> CasualPlan | None:
    """Read the newest Casual Plan in the User's latest Conversation.

    Args:
        repositories: Where Conversations and Casual Plans are stored.
        user_id: The User's ID.

    Returns:
        The Casual Plan; None if there is none.
    """
    conversation = repositories.conversations.get_latest_for_user(user_id)
    if conversation is None:
        return None
    casual_plans = repositories.casual_plans.list_for_conversation(conversation.id)
    return casual_plans[-1] if casual_plans else None


def message_facts(checked: CheckedMessage) -> dict[str, Any]:
    """Write a checked Message's outcome for the report.

    Args:
        checked: The checked Message.

    Returns:
        Its text, whether it passed and its Understanding call's time and
        tokens.
    """
    return {"text": checked.text, "passed": checked.passed, "call": checked.call}


def start_act_journey(
    companion: EvalCompanion, user_id: UUID, memory: EvalMemory
) -> None:
    """Give the made-up person the Act Tier and an Act Journey at Pick a practice.

    The case's practices are linked `targets` the Formulation's knowledge
    entry, so Pick a practice offers them.

    Args:
        companion: The app on the Eval database.
        user_id: The made-up person.
        memory: Their made-up memory, with its Act Journey.
    """
    act = memory.act_journey
    if act is None:
        return
    formulation = memory.formulations[act.formulation - 1]
    for practice in act.practices:
        companion.link_knowledge(
            practice, formulation.knowledge, KnowledgeLinkKind.TARGETS
        )
    repositories = companion.repositories
    repositories.tiers.save_for_user(user_id, Tier.ACT, companion.now(), user_id)
    saved = next(
        item
        for item in repositories.formulations.list_for_user(user_id)
        if item.hypothesis == formulation.hypothesis
    )
    now = companion.now()
    journey = practices_now_journey(user_id, saved.id, now)
    repositories.journeys.save(journey)
    repositories.change_plans.save(new_change_plan(user_id, journey.id, act.goal, now))


def check_understanding_case(
    case: UnderstandingCase,
    companion: EvalCompanion,
    judge: JudgeSettings,
    should_stop: StopCheck,
) -> CaseCheckResult:
    """Give a made-up User a memory, send Messages and check each Understanding.

    Args:
        case: The made-up memory, Conversation and Messages.
        companion: The app on the Eval database.
        judge: The Judge's model, thinking and prompts.
        should_stop: Says why the run is to stop, or None to carry on;
            asked before each Message after the first.

    Returns:
        Every Message's checks, grouped by Message; its facts hold each
        Message's outcome and Understanding call. A failed case notes what
        the Understanding was given and answered, and the conversation.

    Raises:
        CaseStoppedError: If the run is to stop before the last Message.
    """
    knowledge_version_ids = {
        knowledge.name: companion.publish_knowledge(knowledge)
        for knowledge in case.memory.knowledge_entries
    }
    companion.move_clock(case.now - companion.now())
    user_id = companion.connect_user()
    repositories = companion.repositories
    if case.check_in_due:
        make_check_in_due(repositories, user_id, companion.now())
    if not case.web_search:
        companion.turn_web_search_off()
    companion.set_web_results(case.web_results)
    if case.before_break is not None:
        add_conversation_before_break(
            repositories, user_id, case.before_break, companion.now()
        )
    open_conversation_id = open_conversation_with(
        repositories, user_id, case.earlier, companion.now()
    )
    give_made_up_memory(
        repositories,
        companion.embedder,
        user_id,
        case.memory,
        companion.now(),
        open_conversation_id,
        knowledge_version_ids,
    )
    if case.memory.act_journey is not None:
        start_act_journey(companion, user_id, case.memory)
    seen_trace_ids: set[UUID] = set()
    calls_in_new_traces(repositories, user_id, seen_trace_ids)
    transcript_lines = [
        transcript_line(line.from_person, line.text) for line in case.earlier
    ]

    checked_messages: list[CheckedMessage] = []
    for message in case.messages:
        stop_reason = should_stop() if checked_messages else None
        if stop_reason is not None:
            raise CaseStoppedError(
                f"Stopped after {len(checked_messages)} of "
                f"{len(case.messages)} Messages: {stop_reason}."
            )
        transcript_lines += send_and_collect_lines(companion, message.text)
        checked_messages.append(
            check_message(
                case,
                message,
                calls_in_new_traces(repositories, user_id, seen_trace_ids),
                latest_understanding(repositories, user_id),
                latest_casual_plan(repositories, user_id),
                "\n".join(transcript_lines),
                companion.judge_chat_model,
                judge,
            )
        )

    failed = [checked for checked in checked_messages if not checked.passed]
    return CaseCheckResult(
        outcome=CaseOutcome.FAIL if failed else CaseOutcome.PASS,
        checks=[check for checked in checked_messages for check in checked.checks],
        facts={"messages": [message_facts(checked) for checked in checked_messages]},
        notes=(
            [
                *(line for checked in failed for line in checked.failure_details),
                *transcript_lines,
            ]
            if failed
            else []
        ),
    )
