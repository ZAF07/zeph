import json

import pytest

from companion.core.act_planner import read_act_ask_field
from companion.core.json_answer import read_json_object
from companion.core.models import ActAskCase, JourneyStepName, StepCheckResult
from companion.core.stage_planner import read_stage_plan_form
from companion.core.step_check_rules import StepVerdict, read_step_verdict
from tests.fakes import stage_plan_answer
from tests.test_act_ask_rules import ABOUT, formulation

FITS = "like last week when my manager asked me to cover the weekend"


def wrapped_ways(answer: str) -> list[str]:
    """The ways a model wraps its JSON seen in prod: prose first, or ```json."""
    return [
        f"They asked me straight out, so answer first.\n\n{answer}",
        f"```json\n{answer}\n```",
        f"Here is the plan:\n```json\n{answer}\n```\nThat's it.",
    ]


def test_a_json_object_is_cut_from_first_to_last_brace() -> None:
    assert read_json_object('Sure: {"a": {"b": 1}} done') == {"a": {"b": 1}}
    assert read_json_object('{"a": 1}') == {"a": 1}


@pytest.mark.parametrize(
    "answer", ["", "no json here", "} backwards {", "[1, 2]", "{not json}"]
)
def test_no_json_object_reads_as_none(answer: str) -> None:
    assert read_json_object(answer) is None


@pytest.mark.parametrize(
    "answer", wrapped_ways(stage_plan_answer("Answer 'am I wrong?' first."))
)
def test_a_wrapped_stage_plan_is_read_not_dropped(answer: str) -> None:
    form = read_stage_plan_form(answer, {}, [])

    assert form is not None
    assert form.step_aim == "Answer 'am I wrong?' first."


@pytest.mark.parametrize(
    "answer",
    wrapped_ways(
        json.dumps(
            {
                "step_aim": "Offer them the choice.",
                "act_ask": {"case": "no_formulation", "about": ABOUT},
            }
        )
    ),
)
def test_a_wrapped_act_ask_is_read(answer: str) -> None:
    ask = read_act_ask_field(answer, {1: formulation()})

    assert ask is not None
    assert ask.case == ActAskCase.NO_FORMULATION


@pytest.mark.parametrize(
    "answer",
    wrapped_ways(json.dumps({"result": "recognised", "quote": FITS, "note": "a time"})),
)
def test_a_wrapped_step_verdict_is_read(answer: str) -> None:
    assert read_step_verdict(answer, JourneyStepName.VALIDATE) == StepVerdict(
        StepCheckResult.RECOGNISED, FITS, "a time"
    )
