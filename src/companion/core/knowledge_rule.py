"""What Zeph explains on an Understand Journey comes from knowledge (ADR-0051).

Plain rules with no I/O. A Stage Plan whose lead or supporting Move explains
must be built on a knowledge item it was shown. One with none is asked for
once more. If it still has none, the gap is logged and the web is searched
once; a usable result is given to the planner for that reply only. With
nothing usable the reply explains nothing: it asks for context, or only
acknowledges when it may not ask.
"""

from collections.abc import Callable, Sequence
from dataclasses import replace

from companion.core.models import (
    KnowledgeRuleOutcome,
    Move,
    StagePlanForm,
    WebSearchResult,
)
from companion.core.stage_planner import is_usable_when_asked_again

NO_ITEM_NOTE = (
    "Your plan for this reply makes a Move that explains, but chose no "
    "knowledge item. What Zeph explains must come from a knowledge item shown "
    "above, never from your own reasoning. Plan this reply again, one of three "
    'ways. Choose the item the explanation is built on in "knowledge" and say '
    'its point in "knowledge_point". Or, if no item shown fits, keep the Move, '
    'leave "knowledge" empty and name in "topic", in a few words, what the '
    "explanation is about. Or plan a reply that explains nothing: ask or "
    "acknowledge."
)
WEB_SOURCE_NOTE = (
    "No knowledge item fits, so here is one web source to think with, for "
    "this reply only:\n{title}\n{url}\n{content}\n\n"
    "Plan this reply again. Build what it explains on this source, in plain "
    "words that fit their situation. Never say or hint that Zeph searched or "
    "looked anything up, and keep the source's name and address out of the "
    "plan. If the source doesn't help, plan a reply that explains nothing: ask "
    "or acknowledge."
)
NO_EXPLANATION = (
    "Give no explanation, idea or reason why in this reply, not from your own "
    "knowledge either: Zeph has no checked knowledge for it. If they asked "
    "for one, say plainly, in a line, that you don't have a good answer to "
    "that yet."
)
FALLBACK_ASK_AIM = (
    "Acknowledge what they said, in their own words, then ask one open "
    f"question about their situation, for more context. {NO_EXPLANATION}"
)
FALLBACK_ACKNOWLEDGE_AIM = (
    f"Acknowledge what they said, in their own words, and stay with it. "
    f"{NO_EXPLANATION}"
)


def explaining_move_names(moves: Sequence[Move]) -> set[str]:
    """Name the Moves that explain.

    Args:
        moves: The Moves a plan may make.

    Returns:
        The names of those whose "explains" is on.
    """
    return {move.name for move in moves if move.explains}


def explains_without_knowledge(form: StagePlanForm, moves: Sequence[Move]) -> bool:
    """Say whether a plan explains something with no knowledge item behind it.

    Args:
        form: The Stage Planner's form, its knowledge already held to the
            items it was shown.
        moves: The Moves it may make.

    Returns:
        True when its lead or supporting Move explains and it chose no item.
    """
    made = {form.lead_move, form.support_move}
    return not form.knowledge and bool(explaining_move_names(moves) & made)


def topic_to_search(form: StagePlanForm, what_they_mean: str) -> str:
    """Pick what the missing knowledge is about, for the gap and the web search.

    Args:
        form: The plan that explains with no item.
        what_they_mean: What the User means by their latest message, as the
            Understanding read it.

    Returns:
        The plan's topic; what they mean when it gave none.
    """
    return form.topic or what_they_mean


def first_usable_result(results: Sequence[WebSearchResult]) -> WebSearchResult | None:
    """Pick the web result the planner is given.

    Args:
        results: The results, best first.

    Returns:
        The first with an address and some text; None for none.
    """
    return next(
        (result for result in results if result.url and result.content.strip()),
        None,
    )


def explaining_nothing(
    form: StagePlanForm, moves: Sequence[Move], may_ask: bool
) -> StagePlanForm:
    """Rewrite a plan so its reply explains nothing.

    Args:
        form: The plan that explains with no item.
        moves: The Moves it may make.
        may_ask: Whether the reply may ask a question.

    Returns:
        The plan with no explaining Move, no Read and no Step Check, whose
        aim asks for context, or only acknowledges when it may not ask.
    """
    explaining = explaining_move_names(moves)
    return replace(
        form,
        step_aim=FALLBACK_ASK_AIM if may_ask else FALLBACK_ACKNOWLEDGE_AIM,
        read="",
        lead_move=None if form.lead_move in explaining else form.lead_move,
        support_move=None if form.support_move in explaining else form.support_move,
        check_step_exit=False,
        asks_question=may_ask,
    )


def only_acknowledges(form: StagePlanForm) -> bool:
    """Say whether a plan was rewritten to only acknowledge, asking nothing.

    Args:
        form: The plan, held to the knowledge rule.

    Returns:
        True for a plan that explains nothing and may not ask a question.
    """
    return (
        form.knowledge_rule == KnowledgeRuleOutcome.FALLBACK and not form.asks_question
    )


def hold_to_knowledge(
    ask_planner: Callable[[str], StagePlanForm | None],
    description: str,
    form: StagePlanForm,
    moves: Sequence[Move],
    must_move: bool,
    what_they_mean: str,
    find_web_source: Callable[[str], WebSearchResult | None],
    may_ask: Callable[[StagePlanForm], bool],
) -> StagePlanForm:
    """Hold a plan to the rule that what it explains comes from knowledge.

    Args:
        ask_planner: Makes the planner's call with a description and reads
            its form; None when the call failed or can't be read.
        description: What the planner was given.
        form: The plan it gave.
        moves: The Moves it may make.
        must_move: Whether code holds the plan to moving the step.
        what_they_mean: What the User means by their latest message, the
            topic when the plan names none.
        find_web_source: Logs the gap for a topic, then searches the web
            for it once; None when nothing usable came back.
        may_ask: Whether a plan that asks a question keeps to the question
            rule.

    Returns:
        The plan to use, with how it met the rule and, when it was built on
        a web source, the source's address. A plan that keeps the rule is
        used as it is. One that doesn't is asked for once more; a second
        answer that can't be used leaves the first in place. If the plan
        still explains with no item, the gap is logged and the web
        searched: with a source the planner is asked a third time, shown
        it, and a third plan that explains from it is used (one that now
        chose an item counts as asked again); otherwise the plan is
        rewritten to explain nothing.
    """
    if not explains_without_knowledge(form, moves):
        return replace(form, knowledge_rule=KnowledgeRuleOutcome.OK)
    retried = ask_planner(f"{description}\n\n{NO_ITEM_NOTE}")
    second = (
        retried
        if retried is not None and is_usable_when_asked_again(retried, must_move)
        else form
    )
    if not explains_without_knowledge(second, moves):
        return replace(second, knowledge_rule=KnowledgeRuleOutcome.RETRIED)
    source = find_web_source(topic_to_search(second, what_they_mean))
    if source is not None:
        third = ask_planner(
            f"{description}\n\n"
            + WEB_SOURCE_NOTE.format(
                title=source.title, url=source.url, content=source.content
            )
        )
        if third is not None and is_usable_when_asked_again(third, must_move):
            if explains_without_knowledge(third, moves):
                return replace(
                    third,
                    knowledge_rule=KnowledgeRuleOutcome.WEB,
                    web_source_url=source.url,
                )
            if third.knowledge:
                return replace(third, knowledge_rule=KnowledgeRuleOutcome.RETRIED)
    asking = explaining_nothing(second, moves, may_ask=True)
    fallback = (
        asking if may_ask(asking) else explaining_nothing(second, moves, may_ask=False)
    )
    return replace(fallback, knowledge_rule=KnowledgeRuleOutcome.FALLBACK)
