"""Write the replay's side-by-side turns from the worktree database.

For each burst of the owner's texts: what prod said on 11 Dec 2026, what
the new code said, the Director's path, the Journey check's answer, the
Stage Plan (state, Moves, items, question, knowledge rule) and the cost
and wait. Then the Journey memory at the end. Run from the worktree root
once send_chat.py has finished, with the REPLAY_KEY the User was seeded with
and, for a replay that started later, its first turn (the turns before it
were seeded from prod and are left out):

    uv run python .scratch/journey-manager/replay/report.py journey-manager-final 4 \
        > .scratch/journey-manager/replay/turns.md

Cost uses prod's model prices (USD per million tokens, read-only check on
11 Dec 2026). Wait is from the owner's last text in a burst to Zeph's
first reply, so it includes the reply gate's own pause for more texts.
"""

import json
import re
import sys
from datetime import timedelta
from pathlib import Path
from typing import Any

from sqlalchemy import create_engine, text

REPLAY_KEY = sys.argv[1] if len(sys.argv) > 1 else "journey-manager"
FIRST_TURN = int(sys.argv[2]) if len(sys.argv) > 2 else 1
AUTH_ID = f"load-test-replay-{REPLAY_KEY}"
PRICES = {
    "anthropic/claude-haiku-5.5": (0.13, 0.64),
    "anthropic/claude-sonnet-5.5": (2.56, 12.8),
    "deepseek/deepseek-v4.1-flash-1017": (0.38, 1.54),
}
CHATS: list[list[dict[str, Any]]] = json.loads(
    (Path(__file__).parent / "owner_chats.json").read_text()
)


def read_env() -> dict[str, str]:
    """Read the worktree's .env into a dict."""
    values = {}
    for line in Path(".env").read_text().splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            name, value = line.split("=", 1)
            values[name.strip()] = value.strip()
    return values


def rows(connection: Any, sql: str, **values: Any) -> list[Any]:
    """Run a select and return its rows."""
    return list(connection.execute(text(sql), values).mappings())


def cost_of(calls: list[Any]) -> float:
    """Price model calls at prod's prices."""
    return sum(
        call["tokens_in"] * PRICES.get(call["model"], (0, 0))[0] / 1e6
        + call["tokens_out"] * PRICES.get(call["model"], (0, 0))[1] / 1e6
        for call in calls
    )


def item_names(connection: Any, version_ids: list[str]) -> str:
    """Name knowledge versions, in the order given, or say there are none."""
    names = []
    for version_id in version_ids:
        found = rows(
            connection,
            "select item.name from knowledge_versions version "
            "join knowledge_items item on item.id = version.knowledge_item_id "
            "where version.id = cast(:id as uuid)",
            id=version_id,
        )
        names.append(found[0]["name"] if found else version_id)
    return ", ".join(names) or "(none)"


def journey_check_answer(content: dict[str, Any] | None) -> str:
    """Show a Journey check's state change and memory updates in one line."""
    if not content:
        return "(no content kept)"
    found = re.search(r"\{.*\}", content.get("response") or "", re.S)
    try:
        answer = json.loads(found.group(0)) if found else None
    except ValueError:
        answer = None
    if not answer:
        return f"(unreadable: {content.get('response')!r})"
    updates = answer.get("memory_updates") or {}
    parts = [f"state change **{answer.get('state_change')}**"]
    if answer.get("quote"):
        parts.append(f'on "{answer["quote"]}"')
    for name in ("answered", "words", "knowledge"):
        if updates.get(name):
            parts.append(f"{name}: {json.dumps(updates[name], ensure_ascii=False)}")
    if updates.get("scope"):
        parts.append(f"scope: {updates['scope']}")
    return "; ".join(parts)


def turn_report(connection: Any, user_id: Any, start: Any, end: Any) -> list[str]:
    """Describe the new code's reply to one burst, up to the next burst."""
    window = {"user_id": user_id, "start": start, "end": end}
    messages = rows(
        connection,
        "select message.direction, message.content, message.sent_at "
        "from conversation_messages message "
        "join conversations conversation on conversation.id = message.conversation_id "
        "where conversation.user_id = :user_id and message.sent_at >= :start "
        "and message.sent_at < :end order by message.position",
        **window,
    )
    incoming = [message for message in messages if message["direction"] == "incoming"]
    outgoing = [message for message in messages if message["direction"] == "outgoing"]
    lines = ["**Zeph, new code:**", ""]
    lines += [f"> {message['content']}" for message in outgoing] or ["> (no reply)"]
    lines.append("")
    for direction in rows(
        connection,
        "select direction, reason from directions where user_id = :user_id "
        "and made_at >= :start and made_at < :end order by position",
        **window,
    ):
        lines.append(f"- Path: **{direction['direction']}**: {direction['reason']}")
    calls = rows(
        connection,
        "select step, model, tokens_in, tokens_out, duration_ms, content "
        "from model_calls where user_id = :user_id and started_at >= :start "
        "and started_at < :end and trace_kind = 'message' order by position",
        **window,
    )
    for call in calls:
        if call["step"] == "journey_check":
            lines.append(f"- Journey check: {journey_check_answer(call['content'])}")
    for plan in rows(
        connection,
        "select step, form from stage_plans where user_id = :user_id "
        "and made_at >= :start and made_at < :end order by position",
        **window,
    ):
        form = plan["form"]
        question = form.get("question") or ""
        lines += [
            f"- Stage Plan ({plan['step']}): lead **{form.get('lead_move')}**, "
            f"support {form.get('support_move')}, interprets "
            f"{form.get('interprets')}, knowledge rule {form.get('knowledge_rule')}",
            f"  - Aim: {form.get('step_aim')}",
            f"  - Items: {item_names(connection, form.get('knowledge') or [])}",
            f"  - Point: {form.get('knowledge_point') or '(none)'}",
        ]
        if question:
            timing = "asked now" if form.get("question_now") else "queued"
            lines.append(f"  - Question ({timing}): {question}")
        if form.get("web_source_url"):
            lines.append(f"  - Web source: {form['web_source_url']}")
    for plan in rows(
        connection,
        "select need, lead_move, support_move, form from casual_plans "
        "where user_id = :user_id and made_at >= :start and made_at < :end "
        "order by position",
        **window,
    ):
        knowledge = plan["form"].get("knowledge") or {}
        names = [entry["name"] for entry in knowledge.get("entries", [])]
        lines += [
            f"- Casual Plan: need {plan['need']}, lead **{plan['lead_move']}**, "
            f"support {plan['support_move']}, items {', '.join(names) or '(none)'}",
            f"  - Point: {knowledge.get('point') or '(none)'}",
        ]
    if outgoing and incoming:
        seconds = (outgoing[0]["sent_at"] - incoming[-1]["sent_at"]).total_seconds()
        wait = f"wait {seconds:.0f}s after their last text"
    else:
        wait = "no reply"
    lines.append(f"- Cost ${cost_of(calls):.3f}; {wait}")
    lines.append(
        "- Calls: "
        + ", ".join(
            f"{call['step']} {call['duration_ms'] / 1000:.1f}s" for call in calls
        )
    )
    return lines


def memory_report(connection: Any, user_id: Any) -> list[str]:
    """Describe the Journey's states and memory at the end of the replay."""
    lines = ["## The Journey at the end", ""]
    for step in rows(
        connection,
        "select step.step, step.status, step.outcome from journey_steps step "
        "join journeys journey on journey.id = step.journey_id "
        "where journey.user_id = :user_id order by journey.created_at, step.position",
        user_id=user_id,
    ):
        lines.append(
            f"- {step['step']}: {step['status']} {step['outcome'] or ''}".rstrip()
        )
    lines += ["", "**Journey questions:**", ""]
    for question in rows(
        connection,
        "select question, status, answer from journey_questions "
        "where user_id = :user_id order by position",
        user_id=user_id,
    ):
        answer = f' → "{question["answer"]}"' if question["answer"] else ""
        lines.append(f"- [{question['status']}] {question['question']}{answer}")
    lines += ["", "**Matching words:**", ""]
    for words in rows(
        connection,
        "select quote, fit, part from journey_matching_words "
        "where user_id = :user_id order by position",
        user_id=user_id,
    ):
        lines.append(f'- {words["fit"]} ({words["part"]}): "{words["quote"]}"')
    lines += ["", "**Knowledge offered:**", ""]
    for offered in rows(
        connection,
        "select name, said, landed from journey_knowledge_offered "
        "where user_id = :user_id order by position",
        user_id=user_id,
    ):
        lines.append(f"- {offered['name']} ({offered['landed']}): {offered['said']}")
    return lines


def main() -> None:
    """Print the side-by-side turns as Markdown."""
    env = read_env()
    engine = create_engine(
        f"postgresql+psycopg://{env['POSTGRES_USER']}:{env['POSTGRES_PASSWORD']}"
        f"@localhost:{env['POSTGRES_PORT']}/{env['POSTGRES_DB']}"
    )
    with engine.connect() as connection:
        user_id = rows(
            connection, "select id from users where auth_id = :auth", auth=AUTH_ID
        )[0]["id"]
        incoming = rows(
            connection,
            "select message.sent_at from conversation_messages message "
            "join conversations conversation "
            "on conversation.id = message.conversation_id "
            "where conversation.user_id = :user_id and message.direction = 'incoming' "
            "order by message.position",
            user_id=user_id,
        )
        turns = [turn for chat in CHATS for turn in chat]
        starts, position = [], 0
        for turn in turns:
            starts.append(
                incoming[position]["sent_at"] if position < len(incoming) else None
            )
            position += len(turn["texts"])
        ends = [
            following or (start + timedelta(days=1) if start else None)
            for start, following in zip(starts, starts[1:] + [None], strict=True)
        ]
        all_calls = rows(
            connection,
            "select model, tokens_in, tokens_out from model_calls "
            "where user_id = :user_id and trace_kind = 'message'",
            user_id=user_id,
        )
        print(f"Replay cost (reply path, prod prices): ${cost_of(all_calls):.2f}\n")
        for number, (turn, start, end) in enumerate(
            zip(turns, starts, ends, strict=True), 1
        ):
            if number < FIRST_TURN:
                continue
            print(f"## Turn {number} ({turn['sgt']} SGT on prod)\n")
            print("**Owner:**\n")
            print("\n".join(f"> {words}" for _, words in turn["texts"]))
            print("\n**Zeph on prod, 11 Dec:**\n")
            print("\n".join(f"> {words}" for words in turn["prod"]))
            print()
            if start is None or end is None:
                print("(not sent)\n")
                continue
            print("\n".join(turn_report(connection, user_id, start, end)))
            print()
        print("\n".join(memory_report(connection, user_id)))


main()
