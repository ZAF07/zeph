from uuid import UUID, uuid4

import pytest

from companion.core.models import JourneyStepName, StagePlanForm
from companion.core.understand_planner import may_voice_the_point

OWN_ITEM = uuid4()
OTHER_ITEM = uuid4()
ANOTHER_ITEM = uuid4()
POINT = "Say they can drop the expectation and keep the wish."


def plan(*knowledge: UUID, sharing: bool = False) -> StagePlanForm:
    """A Stage Plan form choosing these items, with a point to make."""
    return StagePlanForm(
        step_aim="Offer it back.",
        knowledge=knowledge,
        knowledge_point=POINT,
        check_step_exit=sharing,
    )


def voiced(
    step: JourneyStepName,
    form: StagePlanForm,
    revised_because: str = "",
    overwhelmed: bool = False,
) -> bool:
    """Whether the point reaches the reply; the Formulation's own item is OWN_ITEM."""
    return may_voice_the_point(step, form, revised_because, OWN_ITEM, overwhelmed)


@pytest.mark.parametrize("step", list(JourneyStepName))
def test_a_point_from_another_item_reaches_the_reply_at_every_step(
    step: JourneyStepName,
) -> None:
    assert voiced(step, plan(OTHER_ITEM))
    assert voiced(step, plan(OTHER_ITEM, ANOTHER_ITEM))


@pytest.mark.parametrize(
    "form",
    [plan(OWN_ITEM), plan(OWN_ITEM, OTHER_ITEM), plan(OTHER_ITEM, OWN_ITEM)],
)
def test_a_point_from_the_own_item_waits_at_explore_and_on_the_share_ask(
    form: StagePlanForm,
) -> None:
    assert not voiced(JourneyStepName.EXPLORE, form)
    assert not voiced(JourneyStepName.SHARE, form)


def test_a_point_from_the_own_item_reaches_the_sharing_reply_and_later_steps() -> None:
    assert voiced(JourneyStepName.SHARE, plan(OWN_ITEM, sharing=True))
    assert voiced(JourneyStepName.VALIDATE, plan(OWN_ITEM))
    assert voiced(JourneyStepName.RECOGNISE, plan(OWN_ITEM, OTHER_ITEM))


@pytest.mark.parametrize("step", list(JourneyStepName))
def test_no_point_reaches_the_reply_right_after_a_revise(step: JourneyStepName) -> None:
    assert not voiced(step, plan(OTHER_ITEM), revised_because="it's not that")
    assert not voiced(step, plan(OWN_ITEM), revised_because="it's not that")


@pytest.mark.parametrize("step", list(JourneyStepName))
def test_no_point_reaches_the_reply_while_overwhelmed(step: JourneyStepName) -> None:
    assert not voiced(step, plan(OTHER_ITEM), overwhelmed=True)
    assert not voiced(step, plan(OWN_ITEM, sharing=True), overwhelmed=True)
