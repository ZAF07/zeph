"""Change Plan rules: plain code, no model calls (GRILL D17).

A Change Plan is made when an Act Journey's "Choose a change" step is
reached, with the goal in the User's words. The later Act steps fill it in:
the practice chosen, the plan and its Follow-up times, each try and the
Review's result.
"""

from dataclasses import replace
from datetime import datetime
from uuid import UUID, uuid4

from companion.core.models import (
    ChangePlan,
    ChangePlanStatus,
    ChangePlanTry,
    EvidenceContext,
    KnowledgeEntry,
    ReviewResult,
)


def new_change_plan(
    user_id: UUID,
    journey_id: UUID,
    goal: str,
    now: datetime,
    goal_context: EvidenceContext | None = None,
) -> ChangePlan:
    """Make the Change Plan of an Act Journey.

    Args:
        user_id: The User.
        journey_id: The Act Journey.
        goal: What they want to be different, in their own words.
        now: When it is made.
        goal_context: The exchange around the goal and a note on what it
            shows; None for none.

    Returns:
        An active Change Plan with only its goal and its context.
    """
    return ChangePlan(
        id=uuid4(),
        user_id=user_id,
        journey_id=journey_id,
        goal=goal,
        created_at=now,
        updated_at=now,
        goal_context=goal_context,
    )


def with_practice(
    change_plan: ChangePlan, practice: KnowledgeEntry, now: datetime
) -> ChangePlan:
    """Keep the practice the User chose.

    Args:
        change_plan: The Change Plan.
        practice: The practice's published version.
        now: When they chose it.

    Returns:
        The Change Plan with that practice.
    """
    return replace(
        change_plan,
        practice_version_id=practice.version_id,
        practice_name=practice.name,
        updated_at=now,
    )


def with_plan(
    change_plan: ChangePlan,
    when: str,
    where: str,
    how_often: str,
    follow_up_times: tuple[datetime, ...],
    review_at: datetime,
    now: datetime,
) -> ChangePlan:
    """Keep the plan the User agreed and when the Review is due.

    Args:
        change_plan: The Change Plan.
        when: When they will do it.
        where: Where they will do it.
        how_often: How often they will do it.
        follow_up_times: The times Zeph follows up on each try.
        review_at: When the Review is due.
        now: When they agreed it.

    Returns:
        The Change Plan with that plan, its times in order.
    """
    return replace(
        change_plan,
        plan_when=when,
        plan_where=where,
        plan_how_often=how_often,
        follow_up_times=tuple(sorted(follow_up_times)),
        review_at=review_at,
        updated_at=now,
    )


def with_try(
    change_plan: ChangePlan,
    how_it_went: str,
    now: datetime,
    context: EvidenceContext | None = None,
) -> ChangePlan:
    """Keep how a try went, with the exchange it was said in.

    Args:
        change_plan: The Change Plan.
        how_it_went: What the User said, in their words; "" for nothing.
        now: When they said it.
        context: The exchange around what they said and a note on what it
            shows; None for none.

    Returns:
        The Change Plan with that try added last.
    """
    return replace(
        change_plan,
        tries=(
            *change_plan.tries,
            ChangePlanTry(at=now, how_it_went=how_it_went, context=context),
        ),
        updated_at=now,
    )


def with_review(
    change_plan: ChangePlan, result: ReviewResult, now: datetime
) -> ChangePlan:
    """Keep a Review's result.

    Args:
        change_plan: The Change Plan.
        result: How the Review was judged.
        now: When it was judged.

    Returns:
        The Change Plan with that result; completed when the practice became
        part of their life.
    """
    return replace(
        change_plan,
        review_result=result,
        status=ChangePlanStatus.COMPLETED
        if result == ReviewResult.PART_OF_LIFE
        else change_plan.status,
        updated_at=now,
    )
