from companion.core.journey_check_rules import (
    JourneyCheckVerdict,
    StateChange,
    read_journey_check,
)
from companion.core.models import JourneyStepName
from tests.fakes import journey_check_answer

YES = "ok go on, tell me"


def test_only_a_change_the_state_allows_is_read_and_most_need_a_quote() -> None:
    shared = journey_check_answer("shared", YES, "a yes")

    assert read_journey_check(shared, JourneyStepName.SHARE) == JourneyCheckVerdict(
        StateChange.SHARED, YES, "a yes"
    )
    assert read_journey_check(shared, JourneyStepName.GET_CONTEXT) is None
    assert read_journey_check(
        journey_check_answer("to_share"), JourneyStepName.GET_CONTEXT
    ) == JourneyCheckVerdict(StateChange.TO_SHARE, None, None)
    assert (
        read_journey_check(
            journey_check_answer("aware"), JourneyStepName.EXPLORE_TOGETHER
        )
        is None
    )
    assert read_journey_check("not json", JourneyStepName.SHARE) is None
