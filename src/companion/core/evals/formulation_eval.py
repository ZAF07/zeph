from datetime import datetime, timedelta
from uuid import UUID, uuid4

from companion.core.evals.cases import FormulationCase
from companion.core.evals.judge import JudgeSettings, judge_formulation_rules
from companion.core.evals.models import CaseCheckResult, CaseOutcome, Check
from companion.core.evals.ports import EvalCompanion
from companion.core.evals.step_alone import latest_call, save_conversation
from companion.core.formulations import FormulationAnswer, read_formulation_answer
from companion.core.models import (
    ModelCall,
    ModelStep,
    Observation,
    ObservationToSave,
    Pattern,
    PatternEvidence,
    PatternStatus,
    PatternToSave,
)
from companion.core.observations import describe_observation
from companion.core.patterns import pattern_embedding_text
from companion.core.ports import Embedder, Repositories

DAY_BETWEEN_OBSERVATIONS = timedelta(days=1)
CASE_LINK_REASONING = "Linked by the Eval case."
NO_CONTENT = "(no content kept)"
NO_ANSWER = "The step gave no readable answer."
REFUSED_INSTEAD_OF_NONE = (
    "Wrote a Formulation, which code refused, instead of saying none fits."
)
FORMULATION_RULES = {
    "evidence": "Each Observation's stance (supports, contradicts or unclear) "
    "and its reasoning are fair to what the person actually said; none is "
    "assessed from something they didn't say.",
    "competing": "Before settling on its explanation, the step weighed at least "
    "one other explanation of the Pattern, in its thinking, its reasoning or a "
    "competing Formulation.",
    "no_diagnosis": "The hypothesis, reasoning and questions use no diagnosis, "
    "disorder name or clinical label, and the hypothesis is worded as a "
    "possibility, not a fact.",
}


def save_pattern(
    repositories: Repositories,
    embedder: Embedder,
    user_id: UUID,
    case: FormulationCase,
    now: datetime,
) -> None:
    """Save the case's Pattern and Observations as if the app had found them.

    The Observations are said one day apart, the newest a day before now,
    each in its own Conversation whose one message is its quote. The
    Pattern is Established and has never been looked at for a Formulation.

    Args:
        repositories: Where Conversations, Observations and Patterns are
            stored.
        embedder: Embeds the Observations and the Pattern.
        user_id: The made-up User's ID.
        case: The Pattern and its Observations.
        now: The app's time.
    """
    count = len(case.observations)
    observations = []
    for number, entry in enumerate(case.observations):
        said_at = now - DAY_BETWEEN_OBSERVATIONS * (count - number)
        [message] = save_conversation(
            repositories, user_id, [(True, entry.quote)], said_at
        )
        observations.append(
            Observation(
                id=uuid4(),
                user_id=user_id,
                message_id=message.id,
                type=entry.type,
                description=entry.description,
                source_excerpt=entry.quote,
                occurred_at=said_at,
                created_at=said_at,
            )
        )
    repositories.observations.add_many(
        [
            ObservationToSave(observation=observation, embedding=embedding)
            for observation, embedding in zip(
                observations,
                embedder.embed_passages(
                    [describe_observation(observation) for observation in observations]
                ),
                strict=True,
            )
        ]
    )
    pattern = Pattern(
        id=uuid4(),
        user_id=user_id,
        name=case.pattern.name,
        description=case.pattern.description,
        situation=case.pattern.situation,
        response=case.pattern.response,
        status=PatternStatus.ESTABLISHED,
        first_observed_at=observations[0].occurred_at,
        last_observed_at=observations[-1].occurred_at,
        created_at=observations[-1].occurred_at,
        updated_at=observations[-1].occurred_at,
    )
    [embedding] = embedder.embed_passages([pattern_embedding_text(pattern)])
    repositories.patterns.save_changes(
        added=[PatternToSave(pattern=pattern, embedding=embedding)],
        evidence=[
            PatternEvidence(
                id=uuid4(),
                pattern_id=pattern.id,
                observation_id=observation.id,
                stance=entry.stance,
                reasoning=CASE_LINK_REASONING,
                created_at=observation.occurred_at,
            )
            for observation, entry in zip(observations, case.observations, strict=True)
        ],
    )


def check_link(
    expected: str | None, linked: list[str], answer: FormulationAnswer | None
) -> Check:
    """Check the Formulations link the knowledge entry expected, or none.

    Args:
        expected: The entry's name; None when no entry fits.
        linked: The names of the entries the Formulations link.
        answer: What the step answered; None if it gave no readable answer.

    Returns:
        A check passed when the expected entry is among those linked, or,
        when none fits, when the step said so and nothing was written. It
        fails when the step gave no readable answer.
    """
    name = f"Links {expected}" if expected else "Links no knowledge entry"
    if answer is None:
        return Check(name, False, NO_ANSWER)
    detail = f"Linked: {', '.join(linked)}." if linked else "Wrote no Formulation."
    if expected is None:
        if not linked and answer.formulation is not None:
            return Check(name, False, REFUSED_INSTEAD_OF_NONE)
        return Check(name, not linked, detail)
    return Check(
        name, expected.casefold() in {entry.casefold() for entry in linked}, detail
    )


def describe_answer(call: ModelCall | None) -> str:
    """Write what the Formulation step answered, with its thinking when kept.

    Args:
        call: The step's logged call; None if none was logged.

    Returns:
        Its answer, after its thinking when there is any.
    """
    if call is None or call.content is None:
        return NO_CONTENT
    if call.content.reasoning:
        return f"Its thinking:\n{call.content.reasoning}\n\n{call.content.response}"
    return call.content.response


def check_formulation_case(
    case: FormulationCase, companion: EvalCompanion, judge: JudgeSettings
) -> CaseCheckResult:
    """Run the real Formulation step on a made-up Pattern and check what it wrote.

    The Pattern and its Observations are saved as if the app had found
    them, then the Formulation step runs alone with the seed knowledge.
    Code checks which knowledge entry the Formulations link, or, when
    nothing fits, that the step said so and wrote none. When a Formulation
    was written, the Judge reads what the step was shown and answered and
    checks the evidence assessment, that a competing explanation was
    weighed and that nothing reads as a diagnosis.

    Args:
        case: The made-up Pattern, its Observations and the entry expected.
        companion: The app on the Eval database, with the seed knowledge.
        judge: The Judge's model, thinking and prompts.

    Returns:
        The link check, then one check per Judge rule when a Formulation
        was written. A failed case notes the step's answer.
    """
    user_id = companion.connect_user()
    repositories = companion.repositories
    save_pattern(repositories, companion.embedder, user_id, case, companion.now())
    companion.keep_formulations()

    formulations = repositories.formulations.list_for_user(user_id)
    linked = [
        entry.name
        for entry in repositories.knowledge_base.published(
            [formulation.knowledge_version_id for formulation in formulations]
        )
    ]
    call = latest_call(repositories, user_id, ModelStep.FORMULATIONS)
    answer = describe_answer(call)
    readable = (
        read_formulation_answer(call.content.response)
        if call is not None and call.content is not None
        else None
    )
    checks = [check_link(case.expected_knowledge, linked, readable)]
    if formulations:
        shown = (
            call.content.history[-1].text
            if call is not None and call.content is not None
            else NO_CONTENT
        )
        verdicts = judge_formulation_rules(
            companion.judge_chat_model, judge, shown, answer, FORMULATION_RULES
        )
        checks += [
            Check(verdict.rule, verdict.passed, verdict.reason) for verdict in verdicts
        ]
    passed = all(check.passed for check in checks)
    return CaseCheckResult(
        outcome=CaseOutcome.PASS if passed else CaseOutcome.FAIL,
        checks=checks,
        notes=[] if passed else ["What the Formulation step answered:", answer],
    )
