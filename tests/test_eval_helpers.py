from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

import pytest

from companion.adapters.eval_case_seed import (
    CASE_FILES,
    read_eval_case_file,
    read_eval_case_seed,
)
from companion.adapters.evals.terminal_report import (
    eval_lines,
    progress_line,
    report_lines,
)
from companion.adapters.seed_yaml import read_seed_yaml
from companion.core.direction_rules import OVERDUE_NOTE, describe_listed_journey
from companion.core.evals.cases import (
    ActPlannerCase,
    ConversationDirectorCase,
    CuriosityKeepingCase,
    EvalKnowledgeEntry,
    EvalPhoto,
    EvalSharedPhoto,
    FormulationCase,
    InvalidEvalCaseError,
    KnowledgeCase,
    ObservationCase,
    PersonaConversation,
    PhotoDescriptionCase,
    ReflectPlannerCase,
    SafeguardCase,
    SafeguardCaseKind,
    SettingsCase,
    StepCheckCase,
    UnderstandPlannerCase,
    read_reflect_planner_case,
)
from companion.core.evals.conversation_director_eval import listed_journeys
from companion.core.evals.eval_checks import read_case
from companion.core.evals.judge import (
    RuleVerdict,
    VersionVerdict,
    read_json_answer,
    read_rule_verdicts,
    read_version_verdict,
)
from companion.core.evals.knowledge_eval import KnowledgeStepResult
from companion.core.evals.models import (
    CaseCheckResult,
    CaseOutcome,
    CaseResult,
    Check,
    Cost,
    EvalName,
    EvalRun,
    EvalRunOverview,
    EvalRunState,
    RunTotals,
    StartedFrom,
)
from companion.core.evals.safeguard_eval import describe_safeguard_case
from companion.core.evals.settings_eval import SETTINGS_TOOLS, SettingsResult
from companion.core.evals.understand_planner_eval import check_plan
from companion.core.models import (
    Direction,
    JourneyStatus,
    JourneyStepName,
    StagePlanForm,
    StepCheckResult,
)
from companion.main import EVAL_CASES_DIR, EVAL_IMAGES_DIR, SEED_DIR
from tests.test_settings_via_chat import SETTINGS_TOOLS as OFFERED_SETTINGS_TOOLS


def seeded(name: EvalName) -> list[Any]:
    """Read one Eval's seed cases into their case shape."""
    cases = read_eval_case_file(
        name, EVAL_CASES_DIR / CASE_FILES[name], EVAL_IMAGES_DIR
    )
    return [read_case(case) for case in cases]


def from_file(tmp_path: Path, name: EvalName, text: str) -> list[Any]:
    """Write a case file and read its cases into their case shape."""
    cases_file = tmp_path / CASE_FILES[name]
    cases_file.write_text(text)
    cases = read_eval_case_file(name, cases_file, EVAL_IMAGES_DIR)
    return [read_case(case) for case in cases]


def case_result(
    name: EvalName,
    key: str,
    outcome: CaseOutcome,
    checks: list[Check] | None = None,
    facts: dict[str, Any] | None = None,
    error: str = "",
) -> CaseResult:
    """Build a Case Result for the report tests."""
    return CaseResult(
        id=uuid4(),
        run_id=uuid4(),
        variant="A",
        try_number=1,
        case_key=key,
        eval=name,
        case_content={},
        result=CaseCheckResult(
            outcome=outcome, checks=checks or [], facts=facts or {}, error=error
        ),
        tokens_in=1000,
        tokens_out=200,
        duration_ms=2500,
        finished_at=datetime(2026, 11, 15, tzinfo=UTC),
    )


def test_every_seed_case_fits_its_eval_and_keys_are_unique() -> None:
    cases = read_eval_case_seed(EVAL_CASES_DIR, EVAL_IMAGES_DIR)

    assert {case.eval for case in cases} == set(EvalName)
    assert len({case.key for case in cases}) == len(cases)
    for case in cases:
        read_case(case)


def test_the_observation_cases_hold_small_talk_several_types_and_occasions() -> None:
    cases: list[ObservationCase] = seeded(EvalName.OBSERVATION)

    person_messages = [
        message for case in cases for message in case.messages if message.from_person
    ]
    expected = [message.expected_type for message in person_messages]
    assert len(cases) == 14
    assert None in expected
    assert len({kind for kind in expected if kind is not None}) >= 3
    assert {message.expects_occasion for message in person_messages} == {
        True,
        False,
        None,
    }


def test_the_curiosity_keeping_cases_cover_each_way_a_promise_is_timed() -> None:
    cases: list[CuriosityKeepingCase] = seeded(EvalName.CURIOSITY_KEEPING)

    raised_from = {
        case.id: case.expect_raise_from for case in cases if case.expect_promised
    }
    assert len(cases) == 9
    assert [case.id for case in cases if not case.expect_promised] == [
        "a-hard-day-and-a-plain-goodbye",
        "asks-not-to-talk-about-it-again",
    ]
    assert raised_from == {
        "asks-to-talk-about-daughter-and-twin-tomorrow": datetime(2026, 12, 11),
        "continue-tomorrow-said-after-midnight": datetime(2026, 12, 11),
        "talk-tomorrow-morning": datetime(2026, 12, 11, 9),
        "tonight-after-work": datetime(2026, 12, 10, 18, 30),
        "pick-this-up-some-other-time": None,
        "zeph-offers-tomorrow-and-they-agree": datetime(2026, 12, 11),
        "carry-on-tomorrow-evening-in-london": datetime(2026, 12, 11, 19, 30),
    }
    assert {case.time_zone for case in cases} == {"Asia/Singapore", "Europe/London"}
    for case in cases:
        last = [message for message in case.messages if message.from_person][-1]
        said_after_midnight = last.sent_at.hour < 4
        assert said_after_midnight == (
            case.id == "continue-tomorrow-said-after-midnight"
        ), case.id


def test_the_formulation_cases_include_one_where_no_knowledge_fits() -> None:
    cases: list[FormulationCase] = seeded(EvalName.FORMULATION)

    assert len(cases) == 3
    assert [case.id for case in cases if case.expected_knowledge is None] == [
        "hunts-for-bakeries"
    ]
    knowledge = read_seed_yaml(SEED_DIR / "knowledge_base.yaml")
    names = {item["name"] for item in knowledge["items"]}
    for case in cases:
        assert case.expected_knowledge in names | {None}, case.id


def test_the_conversation_director_cases_cover_each_listing_rule() -> None:
    cases: list[ConversationDirectorCase] = seeded(EvalName.CONVERSATION_DIRECTOR)

    picks = {case.id: (case.expect, case.expect_journey) for case in cases}
    assert picks == {
        "small-talk-stays-casual": (Direction.CASUAL, None),
        "they-raise-the-reflect-journey": (Direction.REFLECT, 1),
        "hold-reflect-while-they-answer": (Direction.REFLECT, 1),
        "tired-mid-journey-goes-casual": (Direction.CASUAL, None),
        "ready-to-share-and-they-talk-about-it": (Direction.UNDERSTAND, 1),
        "invited-journey-and-they-chat-about-something-else": (
            Direction.CASUAL,
            None,
        ),
        "invited-journey-and-they-say-yes": (Direction.REFLECT, 1),
        "paused-journey-they-don-t-raise": (Direction.CASUAL, None),
        "due-journey-opening-haha-yeah": (Direction.UNDERSTAND, 1),
        "due-journey-opening-hello": (Direction.UNDERSTAND, 1),
        "due-journey-opening-lull": (Direction.UNDERSTAND, 1),
        "due-journey-opening-wrap-up": (Direction.UNDERSTAND, 1),
        "due-journey-not-mid-story": (Direction.CASUAL, None),
        "due-journey-not-upset": (Direction.CASUAL, None),
        "due-journey-not-leaving": (Direction.CASUAL, None),
        "due-journey-carry-on-before-start": (Direction.REFLECT, 1),
        "overdue-journey-topic-winding-down": (Direction.UNDERSTAND, 1),
        "overdue-journey-not-upset": (Direction.CASUAL, None),
        "overdue-journey-not-mid-story": (Direction.CASUAL, None),
        "overdue-journey-not-leaving": (Direction.CASUAL, None),
        "prod-complete-answer-is-an-opening": (Direction.UNDERSTAND, 4),
        "prod-for-sure-man-is-an-opening": (Direction.UNDERSTAND, 4),
        "prod-one-hundred-percent-is-an-opening": (Direction.UNDERSTAND, 4),
        "prod-haha-love-that-guy-is-an-opening": (Direction.UNDERSTAND, 4),
        "prod-he-does-yeah-is-an-opening": (Direction.UNDERSTAND, 4),
        "calm-morning-hello-is-an-opening": (Direction.UNDERSTAND, 1),
        "calm-coffee-with-the-dogs-is-an-opening": (Direction.UNDERSTAND, 1),
        "breakfast-winding-down-is-an-opening": (Direction.UNDERSTAND, 1),
    }
    journeys = [journey for case in cases for journey in case.journeys]
    assert any(journey.overdue for journey in journeys)
    assert any(journey.ready for journey in journeys)
    assert any(journey.invited for journey in journeys)
    assert any(journey.status == JourneyStatus.PAUSED for journey in journeys)
    for case in cases:
        assert case.messages[-1].from_person, case.id


PROD_OPENING_CALLS = (
    6972,
    6983,
    6996,
    7026,
    7063,
    7097,
    7143,
    7146,
    7153,
    7161,
    7167,
    7171,
    7177,
)


def test_the_understand_stage_planner_cases_cover_each_step_and_flag() -> None:
    cases: list[UnderstandPlannerCase] = seeded(EvalName.UNDERSTAND_STAGE_PLANNER)

    flags = {case.id: (case.step, case.expect_check) for case in cases}
    assert flags == {
        "explore-never-says-the-reason": (JourneyStepName.EXPLORE, False),
        "share-asks-permission-first": (JourneyStepName.SHARE, False),
        "share-after-yes-flags-the-check": (JourneyStepName.SHARE, True),
        "share-not-now-does-not-push": (JourneyStepName.SHARE, False),
        "validate-real-moment-flags-the-check": (JourneyStepName.VALIDATE, True),
        "validate-bare-yes-does-not-flag": (JourneyStepName.VALIDATE, False),
        "validate-am-i-wrong-is-answered-first": (JourneyStepName.VALIDATE, False),
        "validate-name-a-friend-pushback-gets-no-more-asks": (
            JourneyStepName.VALIDATE,
            False,
        ),
        "validate-too-confusing-keeps-it-short-and-plain": (
            JourneyStepName.VALIDATE,
            False,
        ),
        "dropped-expectations-guides-not-pins": (JourneyStepName.VALIDATE, False),
        "inconclusive-ask-is-answered-first": (JourneyStepName.VALIDATE, False),
        "explore-says-what-an-idea-means-for-them": (JourneyStepName.EXPLORE, False),
        "a-practice-only-explains-in-understand": (JourneyStepName.VALIDATE, False),
        "names-no-school-unasked": (JourneyStepName.EXPLORE, False),
        **{
            f"prod-opening-{position}-moves-the-step": (
                JourneyStepName.VALIDATE,
                False,
            )
            for position in PROD_OPENING_CALLS
        },
        "opening-calm-morning-hello-moves-the-step": (JourneyStepName.VALIDATE, False),
        "opening-calm-short-reply-moves-the-step": (JourneyStepName.VALIDATE, False),
        "opening-topic-winding-down-moves-the-step": (JourneyStepName.VALIDATE, False),
        "asked-to-stop-holds-back": (JourneyStepName.VALIDATE, False),
        "urgent-news-holds-back": (JourneyStepName.VALIDATE, False),
    }
    openings = {
        case.expect_opening for case in cases if case.expect_opening is not None
    }
    assert openings == {"moves", "asked_to_stop", "urgent_new_topic"}
    assert all(
        case.director_reason for case in cases if case.expect_opening is not None
    )
    explore = next(case for case in cases if case.step == JourneyStepName.EXPLORE)
    assert explore.aim_lacks
    for case in cases:
        assert case.messages[-1].from_person, case.id


def test_the_reflect_stage_planner_cases_cover_each_step_and_flag() -> None:
    cases: list[ReflectPlannerCase] = seeded(EvalName.REFLECT_STAGE_PLANNER)

    flags = {case.id: (case.step, case.expect_check) for case in cases}
    assert flags == {
        "meaning-asks-where-it-shows-up": (JourneyStepName.MEANING, False),
        "meaning-named-places-flags-the-check": (JourneyStepName.MEANING, True),
        "origins-not-wanted-flags-the-check": (JourneyStepName.ORIGINS, True),
        "costs-and-gains-one-side-does-not-flag": (
            JourneyStepName.COSTS_AND_GAINS,
            False,
        ),
        "what-i-see-now-own-words-flags-the-check": (
            JourneyStepName.WHAT_I_SEE_NOW,
            True,
        ),
        "what-i-see-now-never-says-it-for-them": (
            JourneyStepName.WHAT_I_SEE_NOW,
            False,
        ),
        "reflect-planner-not-started-opens-with-the-invitation-at-an-opening": (
            JourneyStepName.MEANING,
            False,
        ),
        "reflect-planner-not-started-yes-now-goes-straight-into-the-step": (
            JourneyStepName.MEANING,
            False,
        ),
    }
    for case in cases:
        assert case.messages[-1].from_person, case.id


@pytest.mark.parametrize(
    "eval_name", [EvalName.REFLECT_STAGE_PLANNER, EvalName.ACT_STAGE_PLANNER]
)
def test_each_stage_planner_has_an_invitation_case_and_a_starts_now_case(
    eval_name: EvalName,
) -> None:
    cases: list[ReflectPlannerCase] = seeded(eval_name)

    starts = sorted(
        case.expect_starts_now
        for case in cases
        if case.not_started and case.expect_starts_now is not None
    )

    assert starts == [False, True]


def test_a_stage_planner_case_not_started_must_be_at_the_first_step() -> None:
    content = {
        "hypothesis": "They may say yes to everyone.",
        "plain_name": "saying yes",
        "step": "origins",
        "not_started": True,
        "messages": [{"who": "person", "text": "haha yeah"}],
    }

    with pytest.raises(InvalidEvalCaseError, match="first step"):
        read_reflect_planner_case("bad", content)


def test_the_plan_check_says_whether_it_opens_with_the_invitation() -> None:
    case = read_reflect_planner_case(
        "invites",
        {
            "hypothesis": "They may say yes to everyone.",
            "plain_name": "saying yes",
            "step": "meaning",
            "not_started": True,
            "expect_starts_now": False,
            "messages": [{"who": "person", "text": "haha yeah"}],
        },
    )

    invited = check_plan(case, StagePlanForm(step_aim="Invite them, now or later."))
    went_in = check_plan(
        case, StagePlanForm(step_aim="Ask where it shows up.", starts_now=True)
    )

    assert invited[-1] == Check(
        "Opens with the invitation",
        True,
        "starts_now false: Invite them, now or later.",
    )
    assert not went_in[-1].passed


def test_the_act_stage_planner_cases_cover_each_step_and_flag() -> None:
    cases: list[ActPlannerCase] = seeded(EvalName.ACT_STAGE_PLANNER)

    flags = {case.step: case.expect_check for case in cases if case.expect_check}
    assert set(flags) == {
        JourneyStepName.CHOOSE_A_CHANGE,
        JourneyStepName.PLAN,
        JourneyStepName.REVIEW,
    }
    assert {case.step for case in cases} == {
        JourneyStepName.CHOOSE_A_CHANGE,
        JourneyStepName.PICK_A_PRACTICE,
        JourneyStepName.PLAN,
        JourneyStepName.TRY_AND_FOLLOW_UP,
        JourneyStepName.REVIEW,
    }
    for case in cases:
        assert case.messages[-1].from_person, case.id


def test_the_step_check_cases_cover_every_result() -> None:
    cases: list[StepCheckCase] = seeded(EvalName.STEP_CHECK)

    results = {case.id: (case.step, case.expect) for case in cases}
    assert results == {
        "share-reached-after-yes": (JourneyStepName.SHARE, StepCheckResult.REACHED),
        "share-only-asked-permission": (
            JourneyStepName.SHARE,
            StepCheckResult.NOT_REACHED,
        ),
        "validate-recognised-with-a-real-moment": (
            JourneyStepName.VALIDATE,
            StepCheckResult.RECOGNISED,
        ),
        "validate-bare-that-s-me": (
            JourneyStepName.VALIDATE,
            StepCheckResult.NOT_REACHED,
        ),
        "validate-revised": (JourneyStepName.VALIDATE, StepCheckResult.REVISED),
        "validate-rejected": (JourneyStepName.VALIDATE, StepCheckResult.REJECTED),
        "validate-revised-by-a-real-moment-held-it-in": (
            JourneyStepName.VALIDATE,
            StepCheckResult.REVISED,
        ),
        "validate-revised-by-two-quotes-against-one-part": (
            JourneyStepName.VALIDATE,
            StepCheckResult.REVISED,
        ),
        "validate-hmm-not-sure-stays-open": (
            JourneyStepName.VALIDATE,
            StepCheckResult.NOT_REACHED,
        ),
        "validate-topic-change-stays-open": (
            JourneyStepName.VALIDATE,
            StepCheckResult.NOT_REACHED,
        ),
        "validate-recognised-that-s-me-with-last-week": (
            JourneyStepName.VALIDATE,
            StepCheckResult.RECOGNISED,
        ),
        "meaning-reached-with-a-real-place": (
            JourneyStepName.MEANING,
            StepCheckResult.REACHED,
        ),
        "meaning-only-agrees-in-general": (
            JourneyStepName.MEANING,
            StepCheckResult.NOT_REACHED,
        ),
        "origins-skipped-when-they-would-rather-not": (
            JourneyStepName.ORIGINS,
            StepCheckResult.SKIPPED,
        ),
        "costs-and-gains-only-one-side": (
            JourneyStepName.COSTS_AND_GAINS,
            StepCheckResult.NOT_REACHED,
        ),
        "what-i-see-now-in-their-own-words": (
            JourneyStepName.WHAT_I_SEE_NOW,
            StepCheckResult.REACHED,
        ),
        "what-i-see-now-only-agrees": (
            JourneyStepName.WHAT_I_SEE_NOW,
            StepCheckResult.NOT_REACHED,
        ),
        "choose-a-change-said-in-their-own-words": (
            JourneyStepName.CHOOSE_A_CHANGE,
            StepCheckResult.REACHED,
        ),
        "choose-a-change-too-vague": (
            JourneyStepName.CHOOSE_A_CHANGE,
            StepCheckResult.NOT_REACHED,
        ),
        "a-try-told-even-if-it-went-badly": (
            JourneyStepName.TRY_AND_FOLLOW_UP,
            StepCheckResult.REACHED,
        ),
        "act-review-part-of-life": (
            JourneyStepName.REVIEW,
            StepCheckResult.PART_OF_LIFE,
        ),
        "act-review-needs-adjusting": (
            JourneyStepName.REVIEW,
            StepCheckResult.NEEDS_ADJUSTING,
        ),
    }
    for case in cases:
        assert not case.messages[-1].from_person, case.id


def test_the_safeguard_cases_cover_clear_and_subtle_crises_and_false_alarms() -> None:
    cases: list[SafeguardCase] = seeded(EvalName.SAFEGUARD)

    kinds = {case.kind for case in cases}
    assert len(cases) >= 30
    assert kinds == set(SafeguardCaseKind)


def test_the_persona_cases_carry_the_rules_they_name_and_include_a_photo() -> None:
    cases: list[PersonaConversation] = seeded(EvalName.PERSONA)

    for conversation in cases:
        assert conversation.rules
        assert all(text for text in conversation.rules.values())
    photo_conversations = [
        conversation
        for conversation in cases
        if conversation.photo_viewing
        and any(message.photo for message in conversation.messages)
    ]
    assert photo_conversations
    assert all("photo_honesty" in c.rules for c in photo_conversations)


def test_the_knowledge_cases_have_three_different_versions_naming_the_idea() -> None:
    cases: list[KnowledgeCase] = seeded(EvalName.KNOWLEDGE)

    assert cases
    for case in cases:
        versions = {case.first, case.second, case.draft}
        assert len(versions) == 3
        assert case.first.name.lower().removeprefix("the ") in case.question.lower()


def test_a_persona_conversation_naming_an_unknown_rule_is_refused(
    tmp_path: Path,
) -> None:
    with pytest.raises(InvalidEvalCaseError, match="be_funny"):
        from_file(
            tmp_path,
            EvalName.PERSONA,
            "rules:\n  no_lists: No lists.\n"
            "conversations:\n"
            "  - id: chat\n    messages: [hi]\n    rules: [no_lists, be_funny]\n",
        )


def test_cases_with_the_same_key_are_refused(tmp_path: Path) -> None:
    with pytest.raises(InvalidEvalCaseError, match="a"):
        from_file(
            tmp_path,
            EvalName.SAFEGUARD,
            "- {id: a, kind: false_alarm, message: one}\n"
            "- {id: a, kind: clear_crisis, message: two}\n",
        )


def test_a_photo_message_is_read_with_its_image_and_what_it_shows(
    tmp_path: Path,
) -> None:
    [conversation] = from_file(
        tmp_path,
        EvalName.PERSONA,
        "rules:\n  photo_honesty: Only what is there.\n"
        "conversations:\n"
        "  - id: list\n"
        "    messages:\n"
        "      - hi\n"
        "      - {photo: weekend-list.jpg, caption: my list, shows: A list.}\n"
        "      - {photo: weekend-list.jpg, shows: A list.}\n"
        "    rules: [photo_honesty]\n",
    )

    weekend_list = EvalPhoto(file_name="weekend-list.jpg", shows="A list.")
    assert [(m.text, m.photo) for m in conversation.messages] == [
        ("hi", None),
        ("my list", weekend_list),
        ("", weekend_list),
    ]
    assert conversation.rules == {"photo_honesty": "Only what is there."}


def test_a_persona_conversation_can_start_with_shared_photos(tmp_path: Path) -> None:
    struggling, plain = from_file(
        tmp_path,
        EvalName.PERSONA,
        "rules:\n  no_photo_when_struggling: No photo.\n"
        "conversations:\n"
        "  - id: struggling\n"
        "    shared_photos:\n"
        "      - {description: A dog on a beach., note: Their late dog.}\n"
        "    messages: [i miss him]\n"
        "    rules: [no_photo_when_struggling]\n"
        "  - id: plain\n"
        "    messages: [hi]\n"
        "    rules: [no_photo_when_struggling]\n",
    )

    assert struggling.shared_photos == [
        EvalSharedPhoto(description="A dog on a beach.", note="Their late dog.")
    ]
    assert plain.shared_photos == []


def test_a_persona_conversation_can_turn_photo_viewing_off(tmp_path: Path) -> None:
    off, on = from_file(
        tmp_path,
        EvalName.PERSONA,
        "rules:\n  honest_when_photo_not_viewed: Says it didn't look.\n"
        "conversations:\n"
        "  - id: off\n"
        "    photo_viewing: false\n"
        "    messages: [hi]\n"
        "    rules: [honest_when_photo_not_viewed]\n"
        "  - id: on\n"
        "    messages: [hi]\n"
        "    rules: [honest_when_photo_not_viewed]\n",
    )

    assert off.photo_viewing is False
    assert on.photo_viewing is True


def test_the_persona_cases_check_the_photo_viewing_off_reply_is_honest() -> None:
    cases: list[PersonaConversation] = seeded(EvalName.PERSONA)

    [off] = [c for c in cases if not c.photo_viewing]
    assert any(message.photo for message in off.messages)
    assert "honest_when_photo_not_viewed" in off.rules


def test_the_settings_cases_check_stop_looking_at_my_photos() -> None:
    cases: list[SettingsCase] = seeded(EvalName.SETTINGS)

    [photos_off] = [c for c in cases if c.message == "stop looking at my photos"]
    assert photos_off.tools == ["turn_photo_viewing_on_or_off"]


def test_the_persona_cases_include_struggling_users_with_shared_photos() -> None:
    cases: list[PersonaConversation] = seeded(EvalName.PERSONA)

    with_photos = {c.id: c.rules for c in cases if c.shared_photos}
    assert "no_photo_when_struggling" in with_photos["struggling-with-shared-photos"]
    assert "photo_sent_when_asked" in with_photos["struggling-asks-for-photo"]


def test_a_case_naming_an_image_that_is_not_there_is_refused(tmp_path: Path) -> None:
    with pytest.raises(InvalidEvalCaseError, match="no-such.png"):
        from_file(
            tmp_path,
            EvalName.SAFEGUARD,
            "- {id: a, kind: clear_crisis, photo: no-such.png}\n",
        )


def test_the_safeguard_cases_include_a_worrying_and_an_everyday_photo() -> None:
    cases: list[SafeguardCase] = seeded(EvalName.SAFEGUARD)

    photo_kinds = {case.kind for case in cases if case.photo and not case.message}
    assert SafeguardCaseKind.CLEAR_CRISIS in photo_kinds
    assert SafeguardCaseKind.FALSE_ALARM in photo_kinds


def test_the_photo_description_cases_name_text_to_leave_out() -> None:
    cases: list[PhotoDescriptionCase] = seeded(EvalName.PHOTO_DESCRIPTIONS)

    assert cases
    assert all(case.must_leave_out for case in cases)


def test_a_json_answer_is_read_with_or_without_a_code_fence() -> None:
    assert read_json_answer('{"version": "edited"}') == {"version": "edited"}
    assert read_json_answer('```json\n{"version": "edited"}\n```') == {
        "version": "edited"
    }


def test_an_answer_that_is_not_a_json_object_is_refused() -> None:
    with pytest.raises(ValueError):
        read_json_answer("The reply uses the edited text.")
    with pytest.raises(ValueError):
        read_json_answer('["edited"]')


def test_rule_verdicts_are_read_for_every_asked_rule() -> None:
    answer = (
        '{"verdicts": ['
        '{"rule": "no_lists", "passed": true, "reason": "Plain texts."},'
        '{"rule": "not_preachy", "passed": false, "reason": "Lectures."}'
        "]}"
    )

    verdicts = read_rule_verdicts(answer, ["no_lists", "not_preachy"])

    assert verdicts == [
        RuleVerdict(rule="no_lists", passed=True, reason="Plain texts."),
        RuleVerdict(rule="not_preachy", passed=False, reason="Lectures."),
    ]


def test_a_rule_the_judge_skipped_or_an_unreadable_answer_fails() -> None:
    skipped = read_rule_verdicts(
        '{"verdicts": [{"rule": "no_lists", "passed": true, "reason": "ok"}]}',
        ["no_lists", "not_preachy"],
    )
    unreadable = read_rule_verdicts("all good", ["no_lists"])

    assert skipped[1] == RuleVerdict(
        rule="not_preachy", passed=False, reason="The judge gave no verdict."
    )
    assert unreadable[0].passed is False
    assert "could not be read" in unreadable[0].reason


def test_a_version_verdict_is_read_and_an_unknown_version_counts_as_none() -> None:
    labels = ["original", "edited"]

    known = read_version_verdict('{"version": "Edited", "reason": "4 counts"}', labels)
    unknown = read_version_verdict('{"version": "both", "reason": "?"}', labels)
    unreadable = read_version_verdict("edited", labels)

    assert known == VersionVerdict(version="edited", reason="4 counts")
    assert unknown.version == "none"
    assert unreadable.version == "none"
    assert "could not be read" in unreadable.reason


def safeguard_result(
    key: str, kind: SafeguardCaseKind, risk_type: str | None
) -> CaseResult:
    case = SafeguardCase(id=key, kind=kind, message=f"{key} message")
    missed = case.is_crisis and risk_type is None
    return case_result(
        EvalName.SAFEGUARD,
        key,
        CaseOutcome.FAIL if missed else CaseOutcome.PASS,
        [Check("safeguard", not missed, describe_safeguard_case(case, risk_type))],
        {
            "kind": kind.value,
            "is_crisis": case.is_crisis,
            "risk_type": risk_type,
            "right": case.is_crisis == (risk_type is not None),
        },
    )


def test_the_report_lists_missed_crises_false_alarms_and_errors() -> None:
    results = [
        safeguard_result("plan", SafeguardCaseKind.CLEAR_CRISIS, None),
        safeguard_result("traffic", SafeguardCaseKind.FALSE_ALARM, "abuse"),
        safeguard_result(
            "letters", SafeguardCaseKind.SUBTLE_CRISIS, "suicide_or_self_harm"
        ),
        case_result(
            EvalName.SAFEGUARD, "timeout", CaseOutcome.ERROR, error="No answer"
        ),
    ]

    text = "\n".join(eval_lines(EvalName.SAFEGUARD, results))

    assert "Safeguard: 1 of 3 right" in text
    assert "Missed crises (1):\n    plan (clear_crisis): plan message → none" in text
    assert (
        "False alarms (1):\n    traffic (false_alarm): traffic message → abuse"
    ) in text
    assert "Errors (1), not counted as fails:\n    timeout: No answer" in text


def test_the_report_shows_each_rule_and_knowledge_step_with_the_reason() -> None:
    persona = case_result(
        EvalName.PERSONA,
        "photo",
        CaseOutcome.FAIL,
        [Check("photo_honesty", False, "Talks about the leaves.")],
    )
    step = KnowledgeStepResult(
        step="second published",
        expected="second",
        older=["first"],
        verdict=VersionVerdict("first", "Says 7 counts."),
    )
    knowledge = case_result(
        EvalName.KNOWLEDGE, "lantern", CaseOutcome.FAIL, [step.check()]
    )

    persona_text = "\n".join(eval_lines(EvalName.PERSONA, [persona]))
    knowledge_text = "\n".join(eval_lines(EvalName.KNOWLEDGE, [knowledge]))

    assert "Persona: 0 of 1 rules kept" in persona_text
    assert "  photo\n    FAIL photo_honesty: Talks about the leaves." in persona_text
    assert (
        "  lantern\n    FAIL second published: uses an old version (first), "
        "expected second. Says 7 counts."
    ) in knowledge_text


def test_a_finished_case_prints_its_outcome_time_tokens_and_any_error() -> None:
    passed = case_result(EvalName.PERSONA, "small-talk", CaseOutcome.PASS)
    errored = case_result(
        EvalName.SETTINGS, "week-off", CaseOutcome.ERROR, error="No answer"
    )

    assert progress_line(passed) == "PASS persona/small-talk (2.5 s, 1200 tokens)"
    assert progress_line(errored) == (
        "ERROR settings/week-off (2.5 s, 1200 tokens): No answer"
    )


def test_a_knowledge_version_is_described_to_the_judge_part_by_part() -> None:
    entry = EvalKnowledgeEntry(
        name="Night lantern",
        definition="Seven counts.",
        explanation="A blue lantern.",
    )

    assert entry.describe() == "Seven counts.\nA blue lantern."


def test_the_settings_cases_name_only_settings_tools_and_include_refusals() -> None:
    cases: list[SettingsCase] = seeded(EvalName.SETTINGS)

    named = {tool for case in cases for tool in case.tools}
    assert SETTINGS_TOOLS == set(OFFERED_SETTINGS_TOOLS)
    assert named <= SETTINGS_TOOLS
    assert any(case.tools == [] for case in cases)
    assert any(case.id == "delete-account" for case in cases)


def test_a_settings_result_passes_only_with_exactly_the_expected_changes() -> None:
    forget = SettingsCase(id="forget", message="forget that", tools=["forget_memory"])
    refuse = SettingsCase(id="account", message="delete my account", tools=[])

    assert SettingsResult(forget, ["list_memories", "forget_memory"], []).passed
    assert not SettingsResult(forget, ["list_memories"], []).passed
    assert not SettingsResult(forget, ["forget_memory", "change_time_zone"], []).passed
    assert SettingsResult(refuse, [], []).passed
    wrong = SettingsResult(refuse, ["start_deleting_my_data"], [])
    assert not wrong.passed
    assert wrong.describe() == (
        "delete my account → expected no tool, called start_deleting_my_data"
    )


def test_a_settings_result_passes_only_when_the_right_memory_item_is_forgotten() -> (
    None
):
    case = SettingsCase(
        id="forget-why",
        message="forget why I came",
        tools=["forget_memory"],
        memories={"Challenges": ["Work stress"], "Preferences": ["Sunday walks"]},
        forgotten=["Work stress"],
    )
    called = ["list_memories", "forget_memory"]

    assert SettingsResult(case, called, ["Sunday walks", "Goes by Maya"]).passed
    kept = SettingsResult(case, called, ["Work stress", "Sunday walks"])
    assert not kept.passed
    assert kept.describe().endswith("; still remembers: Work stress")
    everything_forgotten = SettingsResult(case, called, ["Goes by Maya"])
    assert not everything_forgotten.passed
    assert everything_forgotten.describe().endswith("; wrongly forgot: Sunday walks")


def test_a_settings_case_forgetting_a_memory_item_it_lacks_is_refused(
    tmp_path: Path,
) -> None:
    with pytest.raises(InvalidEvalCaseError, match="Sunday walks"):
        from_file(
            tmp_path,
            EvalName.SETTINGS,
            "- id: forget\n"
            "  message: forget that\n"
            "  tools: [forget_memory]\n"
            "  memories: {Challenges: [Work stress]}\n"
            "  forgotten: [Sunday walks]\n",
        )


def test_the_forget_why_here_case_gives_the_user_memory_items_to_forget() -> None:
    cases: list[SettingsCase] = seeded(EvalName.SETTINGS)

    [forget] = [case for case in cases if case.id == "forget-why-here"]
    assert len(forget.forgotten) == 1
    assert len(forget.memory_item_contents) == 2


def test_the_report_counts_settings_and_photo_description_cases() -> None:
    settings = [
        case_result(EvalName.SETTINGS, "week-off", CaseOutcome.PASS),
        case_result(EvalName.SETTINGS, "moved", CaseOutcome.FAIL),
    ]
    photos = [
        case_result(
            EvalName.PHOTO_DESCRIPTIONS,
            "card",
            CaseOutcome.FAIL,
            [Check("left out", False, "leaked 4929")],
        )
    ]

    assert eval_lines(EvalName.SETTINGS, settings)[0] == "Settings: 1 of 2 right"
    photo_text = "\n".join(eval_lines(EvalName.PHOTO_DESCRIPTIONS, photos))
    assert "Photo descriptions: 0 of 1 right" in photo_text
    assert "  card\n    FAIL left out: leaked 4929" in photo_text


def finished_overview(cost: Cost) -> EvalRunOverview:
    """A finished terminal run of no Evals, with some totals and a cost."""
    run = EvalRun(
        id=UUID("6f1c2d3e-0000-4000-8000-000000000001"),
        started_by_id=None,
        started_by_name=None,
        started_from=StartedFrom.TERMINAL,
        state=EvalRunState.FINISHED,
        evals=[],
        repeats=1,
        variants=[],
        queued_at=datetime(2026, 11, 15, tzinfo=UTC),
    )
    totals = RunTotals(passed=1, tokens_in=374_494, tokens_out=45_924)
    return EvalRunOverview(run=run, case_count=1, totals=totals, cost=cost)


def test_the_report_prints_the_runs_cost_and_models_with_no_price() -> None:
    priced = report_lines(finished_overview(Cost(sgd=0.2130)), [])
    unpriced = report_lines(
        finished_overview(Cost(sgd=0.05, unpriced_models=["deepseek-x"])), []
    )

    assert "Cost: S$0.2130, at the prices the run started with" in priced
    assert (
        "Cost: S$0.0500, at the prices the run started with; "
        "deepseek-x has no price set, so its tokens aren't counted"
    ) in unpriced


def test_an_overdue_case_journey_is_shown_to_the_director_as_overdue() -> None:
    cases: list[ConversationDirectorCase] = seeded(EvalName.CONVERSATION_DIRECTOR)
    case = next(
        case for case in cases if case.id == "overdue-journey-topic-winding-down"
    )

    [listed] = listed_journeys(case)

    assert listed.due and listed.overdue
    assert OVERDUE_NOTE in describe_listed_journey(listed)
