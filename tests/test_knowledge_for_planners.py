from uuid import uuid4

from companion.core.knowledge_retrieval import (
    format_knowledge_for_planner,
    format_knowledge_for_reply,
)
from companion.core.models import (
    ChosenClaim,
    ChosenKnowledge,
    KnowledgeClaim,
    KnowledgeEntry,
    KnowledgeLookup,
    KnowledgeNotWhen,
    KnowledgeType,
    PracticeStep,
    ReflectionQuestion,
    Tier,
)

DEFINITION = "Holding someone to a rule they never agreed to."
WHEN_IT_FITS = "When they hold someone close to an unspoken rule."
MECHANISM = "A want is turned into a demand."
LIMITATION = "Never call having standards a flaw."
EXPLANATION = "A should can feel like a plain fact."
CLAIM = "Demands are modestly linked to low mood."
SECOND_CLAIM = "Shoulds go with more effort and more anxiety."
SOURCE = "Vîslă et al. (2016), Irrational beliefs and distress"
QUESTION = "What does this rule protect for you?"
STEP = "Write the rule down"
NOT_WHEN = KnowledgeNotWhen(situation="They are in crisis", why="Listen first.")
POINT = "Ask whether 'friends should ask' feels like a rule to them."


def should_statements() -> KnowledgeEntry:
    """A full knowledge entry with Reflect and Act fields filled."""
    return KnowledgeEntry(
        version_id=uuid4(),
        slug="should-statements",
        name='"Should" statements',
        type=KnowledgeType.MECHANISM,
        version=2,
        framework="REBT",
        definition=DEFINITION,
        explanation=EXPLANATION,
        mechanism=MECHANISM,
        limitations=(LIMITATION,),
        applicability=(WHEN_IT_FITS,),
        claims=(
            KnowledgeClaim(
                type="finding",
                statement=CLAIM,
                epistemic_status="mixed_evidence",
            ),
            KnowledgeClaim(
                type="finding",
                statement=SECOND_CLAIM,
                epistemic_status="well_established",
            ),
        ),
        sources=(SOURCE,),
        reflection_questions=(ReflectionQuestion(question=QUESTION, about="rule"),),
        steps=(PracticeStep(do=STEP, how_long="2 minutes", notice="the must"),),
        not_when=(NOT_WHEN,),
    )


def lookup_of(
    entry: KnowledgeEntry,
    point: str = POINT,
    names_idea: bool = False,
    claims: tuple[ChosenClaim, ...] = (),
) -> KnowledgeLookup:
    """The Casual Planner's pick of one entry, with its point."""
    return KnowledgeLookup(
        entries=(ChosenKnowledge(version_id=entry.version_id, name=entry.name),),
        point=point,
        names_idea=names_idea,
        claims=claims,
    )


def test_the_planner_sees_the_definition_when_it_fits_mechanism_and_limits() -> None:
    entry = should_statements()

    shown = format_knowledge_for_planner(1, entry, Tier.UNDERSTAND)

    assert shown.startswith(
        f'[1] "Should" statements (mechanism, knowledge version {entry.version_id}'
    )
    for text in (DEFINITION, WHEN_IT_FITS, MECHANISM, LIMITATION):
        assert text in shown
    assert EXPLANATION not in shown
    assert SOURCE not in shown


def test_the_planner_sees_each_claim_numbered_so_it_can_name_one() -> None:
    shown = format_knowledge_for_planner(2, should_statements(), Tier.UNDERSTAND)

    assert f"[2.1] {CLAIM} (finding, mixed evidence)" in shown
    assert f"[2.2] {SECOND_CLAIM} (finding, well established)" in shown


def test_reflect_and_act_fields_reach_the_planner_only_per_tier() -> None:
    entry = should_statements()

    understand = format_knowledge_for_planner(1, entry, Tier.UNDERSTAND)
    reflect = format_knowledge_for_planner(1, entry, Tier.REFLECT)
    act = format_knowledge_for_planner(1, entry, Tier.ACT)

    assert QUESTION not in understand
    assert STEP not in understand
    assert QUESTION in reflect
    assert STEP not in reflect
    assert QUESTION in act
    assert STEP in act


def test_not_when_reaches_the_planner_at_every_tier() -> None:
    shown = format_knowledge_for_planner(1, should_statements(), Tier.UNDERSTAND)

    assert f"- {NOT_WHEN.situation}: {NOT_WHEN.why}" in shown


def test_the_reply_gets_the_point_and_never_say_lines_but_no_raw_item() -> None:
    entry = should_statements()

    written = format_knowledge_for_reply(lookup_of(entry), [entry], overwhelmed=False)

    assert POINT in written
    assert "without changing what it says" in written
    assert LIMITATION in written
    assert NOT_WHEN.situation in written
    for raw in (DEFINITION, MECHANISM, WHEN_IT_FITS, CLAIM, SOURCE, QUESTION):
        assert raw not in written


def test_a_chosen_claim_reaches_the_reply_with_its_sources_and_how_sure() -> None:
    entry = should_statements()
    chosen = (ChosenClaim(version_id=entry.version_id, number=1),)

    written = format_knowledge_for_reply(
        lookup_of(entry, claims=chosen), [entry], overwhelmed=False
    )

    assert f"- {CLAIM} (how sure: mixed evidence). Sources: {SOURCE}" in written
    assert SECOND_CLAIM not in written


def test_a_point_that_names_an_idea_is_dropped_while_they_struggle() -> None:
    entry = should_statements()

    flagged = format_knowledge_for_reply(
        lookup_of(entry, names_idea=True), [entry], overwhelmed=True
    )
    by_name = format_knowledge_for_reply(
        lookup_of(entry, point="Tell them about should statements."),
        [entry],
        overwhelmed=True,
    )

    assert flagged == ""
    assert by_name == ""


def test_claims_they_asked_about_still_go_when_the_point_is_dropped() -> None:
    entry = should_statements()
    chosen = (ChosenClaim(version_id=entry.version_id, number=1),)

    written = format_knowledge_for_reply(
        lookup_of(entry, names_idea=True, claims=chosen), [entry], overwhelmed=True
    )

    assert POINT not in written
    assert CLAIM in written
    assert LIMITATION in written


def test_a_point_that_only_shapes_a_question_stays_while_they_struggle() -> None:
    entry = should_statements()

    written = format_knowledge_for_reply(lookup_of(entry), [entry], overwhelmed=True)

    assert POINT in written


def test_a_point_that_names_an_idea_stays_when_they_are_not_overwhelmed() -> None:
    entry = should_statements()

    written = format_knowledge_for_reply(
        lookup_of(entry, names_idea=True), [entry], overwhelmed=False
    )

    assert POINT in written


def test_nothing_reaches_the_reply_without_a_point_or_a_claim() -> None:
    entry = should_statements()

    assert format_knowledge_for_reply(lookup_of(entry, point=""), [entry], False) == ""
    assert format_knowledge_for_reply(lookup_of(entry), [], False) == ""
