"""Tells the Casual Planner about the Held Journey (ADR-0044, ADR-0051).

While a reply is Casual because the User is upset, or because a Journey's
Stage Planner held it back, the Journey that was under way is held, not
dropped. The Casual Planner is told only which Journey is held, so the
Casual reply does no work on it and asks nothing about it: it never sees
the Journey's state or what was asked on it. Going back to the Journey is
the Director's call, at an Opening (ADR-0046).
"""

from uuid import UUID

from companion.core.direction_rules import journey_name
from companion.core.journey_rules import next_step
from companion.core.journeys import formulations_by_id, journey_names
from companion.core.ports import Repositories


def describe_held_journey_for_casual_planner(name: str, held_because: str = "") -> str:
    """Write the Held Journey as the Casual Planner reads it.

    Args:
        name: The Journey's short plain name.
        held_because: Why its Stage Planner held it back this turn, with
            the Director's reason; "" when it was held earlier.

    Returns:
        A few lines: the Journey held open, why when its Stage Planner just
        held it back, and that this reply does no work on it and asks
        nothing about it.
    """
    why = f" {held_because}" if held_because else ""
    return (
        f"A Journey is held open: {name}. Zeph paused it for now.{why} The "
        f"Director decides when to go back to it. Do no work on it in this "
        f"reply and ask nothing about it."
    )


def describe_held_journey(
    repositories: Repositories,
    user_id: UUID,
    journey_id: UUID | None,
    held_because: str = "",
) -> str:
    """Write the Held Journey note for a Casual reply that holds a Journey.

    Args:
        repositories: Where Journeys and Formulations are stored.
        user_id: The User being answered.
        journey_id: The Direction record's Held Journey; None for none.
        held_because: Why its Stage Planner held it back this turn; "" for
            a Journey held earlier.

    Returns:
        The note; "" when no Journey is held, or it is gone or has no step
        left.
    """
    if journey_id is None:
        return ""
    journeys = repositories.journeys.list_for_user(user_id)
    journey = next((item for item in journeys if item.id == journey_id), None)
    if journey is None or next_step(journey) is None:
        return ""
    names = journey_names([journey], formulations_by_id(repositories, user_id))
    return describe_held_journey_for_casual_planner(
        journey_name(journey.stage, names.get(journey.id)), held_because
    )
