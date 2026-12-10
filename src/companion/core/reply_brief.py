"""The Reply Brief: the one shape any Planner's plan reaches the Composer in."""

from collections.abc import Sequence
from dataclasses import dataclass
from uuid import UUID

from companion.core.models import Direction, Move
from companion.core.reply_tools import ReplyGuidance

READ_LINE = (
    "Your Read of what is really going on, to give in this reply as your "
    "view, never as fact: {read}"
)
PAST_DAYS_HEADING = "Past days you looked up for this reply:"


@dataclass(frozen=True)
class ReplyBrief:
    """What the Response Composer is told a reply should do, built by code.

    Any Planner's form is turned into this one shape, so the Composer never
    reads a Planner's form. The fields from `ask_why_note` on are the Casual
    extras: only the Casual Planner fills them.

    Attributes:
        direction: What the reply is for.
        aim: What the reply is for in this moment: for Casual, the Need
            and how to reply to it.
        read: The Read to give in this reply as Zeph's view; "" when it
            isn't said now.
        lead_move: The Move the reply leads with; None for none.
        support_move: The Move that supports it; None for none.
        tone: Lines on how to say it: the guidance for this moment and how
            the User seems.
        knowledge_point: The Planner's knowledge point, with the "never
            say" lines and any claims asked about, given with today's
            guidance; "" for none.
        knowledge: Raw knowledge entries a Stage Planner picked, given as
            an optional extra until the Stage Planners write a knowledge
            point (knowledge-steering issues 04 to 06); "" for none.
        ask_why_note: The note to gently ask why they feel as they do; ""
            when the reply shouldn't ask.
        threads: The Life Threads that matter and those to bring up; ""
            for none.
        curiosities: The Curiosity to ask or follow up; "" for none.
        journey: The Journey items for the reply, in order: the Journey
            step to take, then the direct-ask section; empty for none.
        boundaries: The Life Threads to leave alone and the topics they
            asked Zeph to drop; empty for none.
        past_days: What each look at a past day's messages read, in order.
        woven_check_in: How to weave in the due Check-in; "" for none.
        shared_photo_ids: The User's Shared Photos the reply may send one
            of; empty when none may be sent.
    """

    direction: Direction = Direction.CASUAL
    aim: str = ""
    read: str = ""
    lead_move: Move | None = None
    support_move: Move | None = None
    tone: tuple[str, ...] = ()
    knowledge_point: str = ""
    knowledge: str = ""
    ask_why_note: str = ""
    threads: str = ""
    curiosities: str = ""
    journey: tuple[str, ...] = ()
    boundaries: tuple[str, ...] = ()
    past_days: tuple[str, ...] = ()
    woven_check_in: str = ""
    shared_photo_ids: tuple[UUID, ...] = ()


EMPTY_REPLY_BRIEF = ReplyBrief()


def join_filled(parts: Sequence[str], separator: str) -> str:
    """Join the parts that aren't empty.

    Args:
        parts: The parts, in order.
        separator: What goes between two parts.

    Returns:
        The filled parts joined; "" when none is filled.
    """
    return separator.join(part for part in parts if part)


def guidance_from_brief(brief: ReplyBrief) -> ReplyGuidance:
    """Write the reply's guidance from a Reply Brief, by priority.

    Args:
        brief: The Reply Brief.

    Returns:
        The boundaries; the plan (the aim, the Read when said now, the
        lead and supporting Moves and how to make them, the tone, the "ask
        why" note, then the knowledge point, the Threads, the Curiosity and
        the Journey items);
        and the past days it read, with what the reply remembers.
    """
    lines = [brief.aim] if brief.aim else []
    if brief.read:
        lines.append(READ_LINE.format(read=brief.read))
    if brief.lead_move:
        lines.append(
            f"Lead with: {brief.lead_move.name}. {brief.lead_move.how_to_do_it}"
        )
    if brief.support_move:
        lines.append(
            f"Support it with: {brief.support_move.name}. "
            f"{brief.support_move.how_to_do_it}"
        )
    lines.extend(line for line in brief.tone if line)
    if brief.ask_why_note:
        lines.append(brief.ask_why_note)
    plan = join_filled(
        [
            "\n".join(lines),
            brief.knowledge_point,
            brief.threads,
            brief.curiosities,
            *brief.journey,
        ],
        "\n\n",
    )
    past_days = (
        f"{PAST_DAYS_HEADING}\n\n" + "\n\n".join(brief.past_days)
        if brief.past_days
        else ""
    )
    return ReplyGuidance(
        boundaries=join_filled(brief.boundaries, "\n\n"),
        plan=plan,
        past_days=past_days,
    )
