import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest

from knowledge_pipeline.scripts.approve import approve_item, links_not_approved
from knowledge_pipeline.scripts.item_rules import item_problems, link_problems
from knowledge_pipeline.scripts.items import folder_links, link_gaps
from knowledge_pipeline.scripts.lint import known_item_types, lint_item
from knowledge_pipeline.scripts.paths import ITEMS_DIR
from tests.knowledge_pipeline.helpers import (
    EXAMPLE_TYPES,
    concept_item,
    example_item,
    practice_item,
    write_item_folder,
)

ITEMS = {
    "mechanism": example_item,
    "concept": concept_item,
    "practice": practice_item,
}
SHORT = "Too short."


@pytest.mark.parametrize("make_item", [example_item, concept_item, practice_item])
def test_the_template_of_each_type_passes(make_item: Any, tmp_path: Path) -> None:
    folder = write_item_folder(tmp_path, make_item())

    problems, _ = lint_item(folder, None, EXAMPLE_TYPES)

    assert problems == []


@pytest.mark.parametrize(
    ("item_type", "field"),
    [
        ("mechanism", "origins"),
        ("concept", "reflection_questions"),
        ("concept", "misreadings"),
        ("concept", "not_when"),
        ("practice", "steps"),
        ("practice", "dose"),
        ("practice", "signs_its_working"),
        ("practice", "obstacles"),
        ("practice", "not_when"),
        ("mechanism", "examples"),
        ("concept", "examples"),
        ("practice", "examples"),
        ("mechanism", "look_alike_questions"),
        ("concept", "look_alike_questions"),
        ("practice", "look_alike_questions"),
    ],
)
def test_an_item_missing_a_field_its_type_requires_fails(
    item_type: str, field: str
) -> None:
    item = ITEMS[item_type]()
    del item["version"][field]

    problems = item_problems(item)

    assert any(
        f"version.{field} is required for a {item_type}" in problem
        for problem in problems
    ), problems


def test_a_construct_needs_origins_too() -> None:
    item = example_item()
    item["item"]["type"] = "construct"
    del item["version"]["origins"]

    assert "version.origins is required for a construct: a list of objects." in (
        item_problems(item)
    )


@pytest.mark.parametrize(
    ("item_type", "field", "taken_from"),
    [
        ("mechanism", "steps", "practice"),
        ("mechanism", "dose", "practice"),
        ("mechanism", "signs_its_working", "practice"),
        ("mechanism", "obstacles", "practice"),
        ("mechanism", "not_when", "practice"),
        ("mechanism", "reflection_questions", "concept"),
        ("mechanism", "misreadings", "concept"),
        ("concept", "origins", "mechanism"),
        ("concept", "steps", "practice"),
        ("practice", "origins", "mechanism"),
        ("practice", "reflection_questions", "concept"),
    ],
)
def test_an_item_carrying_a_field_its_type_may_not_have_fails(
    item_type: str, field: str, taken_from: str
) -> None:
    item = ITEMS[item_type]()
    item["version"][field] = ITEMS[taken_from]()["version"][field]

    problems = item_problems(item)

    assert f"version.{field} is not allowed for a {item_type}." in problems


def one_origin(item: dict[str, Any]) -> None:
    del item["version"]["origins"][1]


def no_origins(item: dict[str, Any]) -> None:
    item["version"]["origins"] = []


def says_little_is_known(item: dict[str, Any]) -> None:
    item["version"]["limitations"].append(
        "Little is known about how this develops: no study traces it, so Zeph "
        "never suggests where it came from."
    )


@pytest.mark.parametrize("thins_origins", [one_origin, no_origins])
def test_fewer_than_two_origins_without_saying_little_is_known_fails(
    thins_origins: Any,
) -> None:
    item = example_item()
    thins_origins(item)

    problems = item_problems(item)

    assert any(
        "version.limitations must say 'Little is known about how this develops'"
        in problem
        for problem in problems
    ), problems


@pytest.mark.parametrize("thins_origins", [one_origin, no_origins])
def test_fewer_than_two_origins_pass_when_a_limitation_says_little_is_known(
    thins_origins: Any, tmp_path: Path
) -> None:
    item = example_item()
    thins_origins(item)
    says_little_is_known(item)
    folder = write_item_folder(tmp_path, item)

    problems, _ = lint_item(folder, None, EXAMPLE_TYPES)

    assert problems == []


def six_origins(item: dict[str, Any]) -> None:
    item["version"]["origins"] *= 3


def test_an_item_may_carry_every_origin_that_holds_up(tmp_path: Path) -> None:
    item = example_item()
    six_origins(item)
    folder = write_item_folder(tmp_path, item)

    problems, _ = lint_item(folder, None, EXAMPLE_TYPES)

    assert problems == []


def an_origin_in_a_few_words(item: dict[str, Any]) -> None:
    item["version"]["origins"][0]["looked_like"] = SHORT


def an_origin_with_no_route(item: dict[str, Any]) -> None:
    item["version"]["origins"][0]["route"] = " "


def an_origin_resting_on_no_claim(item: dict[str, Any]) -> None:
    item["version"]["origins"][1]["fact_check_id"] = "FC-099"


def an_origin_with_an_extra_part(item: dict[str, Any]) -> None:
    item["version"]["origins"][0]["source"] = "a book"


def three_questions(item: dict[str, Any]) -> None:
    del item["version"]["reflection_questions"][3]


def seven_questions(item: dict[str, Any]) -> None:
    item["version"]["reflection_questions"] *= 2


def a_yes_or_no_question(item: dict[str, Any]) -> None:
    item["version"]["reflection_questions"][0]["question"] = (
        "Do you think this is yours to control?"
    )


def a_question_without_a_question_mark(item: dict[str, Any]) -> None:
    item["version"]["reflection_questions"][1]["question"] = "Tell me what is yours."


def a_question_tied_to_nothing(item: dict[str, Any]) -> None:
    item["version"]["reflection_questions"][2]["about"] = "Control."


def one_misreading(item: dict[str, Any]) -> None:
    del item["version"]["misreadings"][1]


def a_misreading_with_a_thin_correction(item: dict[str, Any]) -> None:
    item["version"]["misreadings"][0]["correction"] = SHORT


def no_not_when(item: dict[str, Any]) -> None:
    item["version"]["not_when"] = []


def a_not_when_with_no_why(item: dict[str, Any]) -> None:
    del item["version"]["not_when"][0]["why"]


def a_not_when_resting_on_no_claim(item: dict[str, Any]) -> None:
    del item["version"]["not_when"][0]["fact_check_id"]


def one_step(item: dict[str, Any]) -> None:
    del item["version"]["steps"][1:]


def a_step_without_how_long(item: dict[str, Any]) -> None:
    item["version"]["steps"][0]["how_long"] = ""


def a_step_with_nothing_to_notice(item: dict[str, Any]) -> None:
    item["version"]["steps"][1]["notice"] = "Your body."


def a_step_in_a_few_words(item: dict[str, Any]) -> None:
    item["version"]["steps"][2]["do"] = "Come back."


def a_dose_without_how_often(item: dict[str, Any]) -> None:
    del item["version"]["dose"]["how_often"]


def a_dose_without_try_for(item: dict[str, Any]) -> None:
    item["version"]["dose"]["try_for"] = ""


def a_dose_resting_on_no_claim(item: dict[str, Any]) -> None:
    item["version"]["dose"]["fact_check_id"] = "FC-002"


def a_dose_resting_on_a_limitation(item: dict[str, Any]) -> None:
    item["version"]["dose"]["fact_check_id"] = "FC-003"


def an_origin_resting_on_the_definition(item: dict[str, Any]) -> None:
    item["version"]["origins"][0]["fact_check_id"] = "FC-001"


def a_not_when_resting_on_a_finding(item: dict[str, Any]) -> None:
    item["version"]["not_when"][0]["fact_check_id"] = "FC-004"


def a_leading_question(item: dict[str, Any]) -> None:
    item["version"]["reflection_questions"][3]["question"] = (
        "Might it help to let go of the outcome?"
    )


def a_dose_as_text(item: dict[str, Any]) -> None:
    item["version"]["dose"] = "10 minutes a day"


def two_signs(item: dict[str, Any]) -> None:
    del item["version"]["signs_its_working"][2]


def a_sign_in_a_few_words(item: dict[str, Any]) -> None:
    item["version"]["signs_its_working"][0] = "Feels better."


def one_obstacle(item: dict[str, Any]) -> None:
    del item["version"]["obstacles"][1]


def an_obstacle_with_no_way_through(item: dict[str, Any]) -> None:
    item["version"]["obstacles"][0]["way_through"] = "Keep going."


def an_obstacle_without_how_it_feels(item: dict[str, Any]) -> None:
    del item["version"]["obstacles"][1]["feels_like"]


@pytest.mark.parametrize(
    ("item_type", "thins_it", "expected"),
    [
        (
            "mechanism",
            an_origin_in_a_few_words,
            "origins[0].looked_like needs at least 6 words; it has 2.",
        ),
        ("mechanism", an_origin_with_no_route, "origins[0].route is required."),
        (
            "mechanism",
            an_origin_resting_on_no_claim,
            "origins[1].fact_check_id is 'FC-099', not one of the item's claims.",
        ),
        (
            "mechanism",
            an_origin_with_an_extra_part,
            "origins[0].source is not a part of this field.",
        ),
        ("concept", three_questions, "reflection_questions needs at least 4 entries"),
        ("concept", seven_questions, "reflection_questions takes at most 6 entries"),
        (
            "concept",
            a_yes_or_no_question,
            "reflection_questions[0].question starts with 'do'; an open question "
            "starts with one of: what, how, where, when, which, who.",
        ),
        (
            "concept",
            a_question_without_a_question_mark,
            "reflection_questions[1].question must end with a question mark.",
        ),
        (
            "concept",
            a_question_tied_to_nothing,
            "reflection_questions[2].about needs at least 6 words; it has 1.",
        ),
        ("concept", one_misreading, "misreadings needs at least 2 entries"),
        (
            "concept",
            a_misreading_with_a_thin_correction,
            "misreadings[0].correction needs at least 6 words",
        ),
        ("concept", no_not_when, "not_when needs at least 1 entries; it has 0."),
        ("practice", no_not_when, "not_when needs at least 1 entries; it has 0."),
        (
            "concept",
            a_not_when_with_no_why,
            "not_when[0].why needs at least 6 words; it has 0.",
        ),
        (
            "practice",
            a_not_when_resting_on_no_claim,
            "not_when[0].fact_check_id is 'None', not one of the item's claims.",
        ),
        ("practice", one_step, "steps needs at least 2 entries; it has 1."),
        ("practice", a_step_without_how_long, "steps[0].how_long is required."),
        (
            "practice",
            a_step_with_nothing_to_notice,
            "steps[1].notice needs at least 6 words; it has 2.",
        ),
        (
            "practice",
            a_step_in_a_few_words,
            "steps[2].do needs at least 6 words; it has 2.",
        ),
        ("practice", a_dose_without_how_often, "dose.how_often is required."),
        ("practice", a_dose_without_try_for, "dose.try_for is required."),
        (
            "practice",
            a_dose_resting_on_no_claim,
            "dose.fact_check_id is 'FC-002', not one of the item's claims.",
        ),
        (
            "practice",
            a_dose_resting_on_a_limitation,
            "dose.fact_check_id is 'FC-003', a limitation claim; it must name a "
            "finding claim.",
        ),
        (
            "mechanism",
            an_origin_resting_on_the_definition,
            "origins[0].fact_check_id is 'FC-001', a definition claim; it must "
            "name a finding claim.",
        ),
        (
            "concept",
            a_not_when_resting_on_a_finding,
            "not_when[0].fact_check_id is 'FC-004', a finding claim; it must name "
            "a limitation claim.",
        ),
        (
            "concept",
            a_leading_question,
            "reflection_questions[3].question starts with 'might'",
        ),
        ("practice", a_dose_as_text, "dose is required for a practice: one object."),
        (
            "practice",
            two_signs,
            "signs_its_working is required for a practice: at least 3 sentences.",
        ),
        (
            "practice",
            a_sign_in_a_few_words,
            "signs_its_working[0] needs at least 6 words.",
        ),
        ("practice", one_obstacle, "obstacles needs at least 2 entries; it has 1."),
        (
            "practice",
            an_obstacle_with_no_way_through,
            "obstacles[0].way_through needs at least 6 words; it has 2.",
        ),
        (
            "practice",
            an_obstacle_without_how_it_feels,
            "obstacles[1].feels_like needs at least 6 words; it has 0.",
        ),
    ],
)
def test_a_field_below_its_minimum_depth_fails(
    item_type: str, thins_it: Any, expected: str
) -> None:
    item = ITEMS[item_type]()
    thins_it(item)

    problems = item_problems(item)

    assert any(expected in problem for problem in problems), problems


def test_a_link_to_an_unknown_slug_fails(tmp_path: Path) -> None:
    item = concept_item()
    item["links"]["pairs_with"] = ["catastrophising-example", "no-such-item"]
    folder = write_item_folder(tmp_path, item)

    problems, _ = lint_item(folder, None, EXAMPLE_TYPES)

    assert problems == [
        "links.pairs_with names 'no-such-item', which is not in items/ or the database."
    ]


@pytest.mark.parametrize(
    ("make_item", "links", "expected"),
    [
        (
            concept_item,
            {"targets": ["catastrophising-example"]},
            "links.targets is not allowed for a concept; only a practice has it.",
        ),
        (
            practice_item,
            {"pairs_with": ["catastrophising-example"]},
            "links.pairs_with is not allowed for a practice; only a concept has it.",
        ),
        (
            example_item,
            {"pairs_with": ["some-construct"]},
            "links.pairs_with is not allowed for a mechanism; only a concept has it.",
        ),
        (
            practice_item,
            {"targets": ["a-concept"]},
            "links.targets names 'a-concept', a concept; a link must point to a "
            "construct or mechanism.",
        ),
        (
            practice_item,
            {"targets": ["body-scan-example"]},
            "links.targets links the item to itself.",
        ),
        (
            practice_item,
            {"helps_with": ["some-construct"]},
            "links.helps_with is not a kind of link.",
        ),
        (
            practice_item,
            {"targets": "some-construct"},
            "links.targets must be a list of slugs.",
        ),
    ],
)
def test_a_link_of_the_wrong_kind_or_to_the_wrong_type_fails(
    make_item: Any, links: dict[str, Any], expected: str
) -> None:
    item = make_item()
    item["links"] = links
    types = {
        **EXAMPLE_TYPES,
        "some-construct": "construct",
        "a-concept": "concept",
        "body-scan-example": "practice",
    }

    assert link_problems(item, types) == [expected]


def test_link_slugs_are_known_from_the_items_folder_and_the_database(
    tmp_path: Path,
) -> None:
    write_item_folder(tmp_path, example_item())
    (tmp_path / "half-made").mkdir()
    in_database = {"perfectionism": "construct", "catastrophising-example": "concept"}

    types = known_item_types(tmp_path, in_database)

    assert types == {
        "perfectionism": "construct",
        "catastrophising-example": "mechanism",
    }


def test_approval_needs_every_linked_item_approved_already_or_with_it() -> None:
    item = practice_item()
    item["links"]["targets"] = ["catastrophising-example", "still-a-draft"]

    not_approved = links_not_approved(item, {"catastrophising-example"})

    assert not_approved == ["still-a-draft"]
    assert links_not_approved(example_item(), set()) == []


def test_the_approved_copy_keeps_the_fields_and_links(tmp_path: Path) -> None:
    folder = write_item_folder(tmp_path, practice_item())

    approved_file = approve_item(
        folder, tmp_path / "approved", "owner", datetime(2026, 12, 5, tzinfo=UTC)
    )

    approved = json.loads(approved_file.read_text("utf-8"))
    assert approved["links"] == {"targets": ["catastrophising-example"]}
    assert approved["version"]["dose"] == practice_item()["version"]["dose"]


def test_link_gaps_name_each_construct_and_mechanism_missing_a_concept_or_practice(
    tmp_path: Path,
) -> None:
    write_item_folder(tmp_path, practice_item())
    types = {
        "catastrophising-example": "mechanism",
        "perfectionism": "construct",
        "rumination": "mechanism",
        "body-scan-example": "practice",
        "a-lens": "concept",
    }
    in_database = {("a-lens", "pairs_with", "rumination")}

    links = folder_links(tmp_path) | in_database

    assert links == {
        ("body-scan-example", "targets", "catastrophising-example"),
        ("a-lens", "pairs_with", "rumination"),
    }
    assert link_gaps(types, links) == [
        "catastrophising-example (mechanism): no concept",
        "perfectionism (construct): no concept or practice",
        "rumination (mechanism): no practice",
    ]


def an_example_without_why(item: dict[str, Any]) -> None:
    del item["version"]["examples"][0]["why"]


def an_example_with_an_empty_bad_reply(item: dict[str, Any]) -> None:
    item["version"]["examples"][1]["bad"] = " "


def an_example_whose_user_line_is_not_text(item: dict[str, Any]) -> None:
    item["version"]["examples"][2]["user"] = 42


def an_example_with_an_extra_key(item: dict[str, Any]) -> None:
    item["version"]["examples"][0]["situation"] = "At work, after a meeting."


def an_example_on_a_move_outside_understand(item: dict[str, Any]) -> None:
    item["version"]["examples"][0]["move"] = "Guide"


def two_examples_on_the_same_move(item: dict[str, Any]) -> None:
    item["version"]["examples"][1]["move"] = item["version"]["examples"][0]["move"]


def two_examples(item: dict[str, Any]) -> None:
    del item["version"]["examples"][2]


def a_look_alike_without_what_it_tells_apart(item: dict[str, Any]) -> None:
    del item["version"]["look_alike_questions"][0]["tells_apart_from"]


def a_closed_look_alike_question(item: dict[str, Any]) -> None:
    item["version"]["look_alike_questions"][1]["question"] = "Do you worry a lot?"


def one_look_alike(item: dict[str, Any]) -> None:
    del item["version"]["look_alike_questions"][1:]


@pytest.mark.parametrize(
    ("item_type", "breaks_it", "expected"),
    [
        ("mechanism", an_example_without_why, "examples[0].why needs at least 6"),
        ("concept", an_example_with_an_empty_bad_reply, "examples[1].bad is required"),
        ("practice", an_example_whose_user_line_is_not_text, "examples[2].user is"),
        (
            "mechanism",
            an_example_with_an_extra_key,
            "examples[0].situation is not a part of this field.",
        ),
        ("mechanism", an_example_on_a_move_outside_understand, "is 'Guide', not one"),
        ("concept", two_examples_on_the_same_move, "each example needs its own Move"),
        ("practice", two_examples, "examples needs at least 3 entries; it has 2."),
        (
            "mechanism",
            a_look_alike_without_what_it_tells_apart,
            "look_alike_questions[0].tells_apart_from is required.",
        ),
        (
            "concept",
            a_closed_look_alike_question,
            "look_alike_questions[1].question starts with 'do'",
        ),
        (
            "practice",
            one_look_alike,
            "look_alike_questions needs at least 2 entries; it has 1.",
        ),
    ],
)
def test_an_example_or_look_alike_question_the_app_cannot_use_fails(
    item_type: str, breaks_it: Any, expected: str
) -> None:
    item = ITEMS[item_type]()
    breaks_it(item)

    problems = item_problems(item)

    assert any(expected in problem for problem in problems), problems


CALIBRATION_ITEMS = (
    "avoidant-attachment",
    "rejection-sensitivity",
    "should-statements",
    "mind-reading",
    "dichotomy-of-control",
    "self-compassion",
)


@pytest.mark.parametrize("slug", CALIBRATION_ITEMS)
def test_the_calibration_items_pass_lint(slug: str) -> None:
    item_types = known_item_types(ITEMS_DIR, {})

    problems, _ = lint_item(ITEMS_DIR / slug, None, item_types)

    assert problems == []


def test_a_question_may_open_with_a_contraction_of_an_open_word() -> None:
    item = example_item()
    item["version"]["look_alike_questions"][0]["question"] = (
        "What’s on your mind more: the worst case, or the most likely one?"
    )
    item["version"]["look_alike_questions"][1]["question"] = (
        "How's it different from how you see things in general?"
    )

    assert item_problems(item) == []
