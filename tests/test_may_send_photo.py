from companion.core.casual_planner import may_send_photo
from companion.core.models import (
    CasualPlanForm,
    Distress,
    MoodIntensity,
    UnderstandingForm,
)


def understanding(overwhelmed: bool, asked_for_photo: bool) -> UnderstandingForm:
    """An Understanding form that differs only in the two photo fields."""
    return UnderstandingForm(
        mood="scared",
        intensity=MoodIntensity.HIGH,
        cause_known=True,
        distress=Distress.OVERWHELMED if overwhelmed else Distress.HURTING,
        asked_for_photo=asked_for_photo,
    )


def plan(photo_fits: bool) -> CasualPlanForm:
    """A Casual Plan form that differs only in whether a photo fits."""
    return CasualPlanForm(need="Be heard", photo_fits=photo_fits)


def test_a_photo_may_be_sent_unless_the_user_is_overwhelmed_and_did_not_ask() -> None:
    allowed = plan(photo_fits=True)

    assert may_send_photo(understanding(False, False), allowed)
    assert may_send_photo(understanding(False, True), allowed)
    assert may_send_photo(understanding(True, True), allowed)
    assert not may_send_photo(understanding(True, False), allowed)


def test_the_casual_planner_can_rule_a_photo_out_whatever_the_user_asked() -> None:
    ruled_out = plan(photo_fits=False)

    assert not may_send_photo(understanding(False, False), ruled_out)
    assert not may_send_photo(understanding(True, True), ruled_out)
