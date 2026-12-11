"""Write the replay's side-by-side report from the worktree database.

For each pair's replay User: per turn, the owner's texts, Zeph's replies word
for word, the Director's path, the Fit Check's picks, the planner's Read,
aim, Moves and items, and the cost and wait of the reply. Run from the
worktree root once every pair has replayed:

    uv run python .scratch/knowledge-led-replies/replay/report.py \
        > .scratch/knowledge-led-replies/replay/REPLAY.md

Cost uses prod's model prices (USD per million tokens, read-only check on
11 Dec 2026). Wait is from the owner's last text in a burst to Zeph's first
reply, so it includes the reply gate's own pause for more texts.
"""

import json
import re
from pathlib import Path
from typing import Any

from sqlalchemy import create_engine, text

PAIRS = (
    ("haiku-sonnet", "Haiku / Sonnet (the grill's 'today')"),
    ("haikuhigh-sonnet", "Haiku on high thinking effort / Sonnet"),
    ("sonnet-sonnet", "Sonnet / Sonnet (prod today)"),
    (
        "fix-sonnet-sonnet",
        "Sonnet / Sonnet again, with a prompt line later dropped (0189)",
    ),
    ("sonnet-haiku", "Sonnet / Haiku"),
    ("haiku-haiku", "Haiku / Haiku"),
)
PRICES = {
    "anthropic/claude-haiku-5.5": (0.13, 0.64),
    "anthropic/claude-haiku-5.5#high": (0.13, 0.64),
    "anthropic/claude-sonnet-5.5": (2.56, 12.8),
    "deepseek/deepseek-v4.1-flash-1017": (0.38, 1.54),
}
CARD_LINE = re.compile(r"^\[(\d+)\] (.+?) \(")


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


def fit_check_picks(content: dict[str, Any] | None) -> str:
    """Name the items a Fit Check call picked, from its kept content."""
    if not content:
        return "(no content kept)"
    cards = {}
    for line in content["history"][-1]["text"].splitlines():
        found = CARD_LINE.match(line)
        if found:
            cards[int(found.group(1))] = found.group(2)
    try:
        numbers = json.loads(re.search(r"\{.*\}", content["response"], re.S).group(0))[
            "fits"
        ]
    except (AttributeError, KeyError, ValueError):
        return f"(unreadable: {content['response']!r})"
    return ", ".join(cards.get(number, f"#{number}") for number in numbers) or "nothing"


def item_names(connection: Any, version_ids: list[str]) -> list[str]:
    """Name knowledge versions, in the order given."""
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
    return names


def names_or_none(connection: Any, form: dict[str, Any]) -> str:
    """Name a plan's knowledge items, or say there are none."""
    names = item_names(connection, form.get("knowledge") or [])
    return ", ".join(names) or "(none)"


def turn_report(connection: Any, user_id: Any, start: Any, end: Any) -> list[str]:
    """Describe one turn: from the first text of a burst to the next burst."""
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
    lines = ["", "**Zeph:**", ""]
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
        if call["step"] == "knowledge_fit_check":
            lines.append(f"- Fit Check picked: {fit_check_picks(call['content'])}")
    for plan in rows(
        connection,
        "select step, form from stage_plans where user_id = :user_id "
        "and made_at >= :start and made_at < :end order by position",
        **window,
    ):
        form = plan["form"]
        lines += [
            f"- Stage Plan ({plan['step']}): lead **{form.get('lead_move')}**, "
            f"support {form.get('support_move')}, asks a question: "
            f"{form.get('asks_question')}, "
            f"check step exit: {form.get('check_step_exit')}",
            f"  - Read: {form.get('read') or '(none)'}",
            f"  - Aim: {form.get('step_aim')}",
            f"  - Items: {names_or_none(connection, form)}",
            f"  - Point: {form.get('knowledge_point') or '(none)'}",
        ]
    for plan in rows(
        connection,
        "select need, lead_move, support_move, form from casual_plans "
        "where user_id = :user_id and made_at >= :start and made_at < :end "
        "order by position",
        **window,
    ):
        form = plan["form"]
        lines += [
            f"- Casual Plan: need {plan['need']}, lead **{plan['lead_move']}**, "
            f"support {plan['support_move']}",
            f"  - Guidance: {form.get('guidance') or '(none)'}",
            f"  - Items: {names_or_none(connection, form)}",
            f"  - Point: {form.get('knowledge_point') or '(none)'}",
        ]
    cost = sum(
        call["tokens_in"] * PRICES.get(call["model"], (0, 0))[0] / 1e6
        + call["tokens_out"] * PRICES.get(call["model"], (0, 0))[1] / 1e6
        for call in calls
    )
    by_step = ", ".join(
        f"{call['step']} {call['duration_ms'] / 1000:.1f}s" for call in calls
    )
    wait = (
        (outgoing[0]["sent_at"] - incoming[-1]["sent_at"]).total_seconds()
        if outgoing and incoming
        else None
    )
    lines.append(
        f"- Cost ${cost:.3f}; wait {wait:.0f}s after their last text"
        if wait is not None
        else f"- Cost ${cost:.3f}; no reply"
    )
    lines.append(f"- Calls: {by_step}")
    return lines


def pair_turns(
    connection: Any, key: str
) -> tuple[list[list[str]], list[list[str]], float]:
    """Report every turn of one pair's replay User."""
    user = rows(
        connection,
        "select id from users where auth_id = :auth",
        auth=f"load-test-replay-{key}",
    )
    if not user:
        return [], [], 0.0
    user_id = user[0]["id"]
    incoming = rows(
        connection,
        "select message.content, message.sent_at from conversation_messages message "
        "join conversations conversation on conversation.id = message.conversation_id "
        "where conversation.user_id = :user_id and message.direction = 'incoming' "
        "order by message.position",
        user_id=user_id,
    )
    starts, texts, previous = [], [], None
    for message in incoming:
        if previous is None or (message["sent_at"] - previous).total_seconds() > 25:
            starts.append(message["sent_at"])
            texts.append([])
        texts[-1].append(message["content"])
        previous = message["sent_at"]
    ends = starts[1:] + [starts[-1].replace(year=starts[-1].year + 1)]
    turns = [
        turn_report(connection, user_id, start, end)
        for start, end in zip(starts, ends, strict=True)
    ]
    total = rows(
        connection,
        "select model, sum(tokens_in) as tokens_in, sum(tokens_out) as tokens_out "
        "from model_calls where user_id = :user_id and trace_kind = 'message' "
        "group by model",
        user_id=user_id,
    )
    cost = sum(
        row["tokens_in"] * PRICES.get(row["model"], (0, 0))[0] / 1e6
        + row["tokens_out"] * PRICES.get(row["model"], (0, 0))[1] / 1e6
        for row in total
    )
    return texts, turns, cost


def main() -> None:
    """Print the report as Markdown."""
    env = read_env()
    engine = create_engine(
        f"postgresql+psycopg://{env['POSTGRES_USER']}:{env['POSTGRES_PASSWORD']}"
        f"@localhost:{env['POSTGRES_PORT']}/{env['POSTGRES_DB']}"
    )
    with engine.connect() as connection:
        reports = {key: pair_turns(connection, key) for key, _ in PAIRS}
    print("# Replay of the owner's 13:05 chat, by model pair (planner / Composer)\n")
    print("| Pair | Cost of the replay (reply path) |\n|---|---|")
    for key, label in PAIRS:
        print(f"| {label} | ${reports[key][2]:.2f} |")
    owner_texts = next((texts for texts, _, _ in reports.values() if texts), [])
    for number, texts in enumerate(owner_texts, start=1):
        print(f"\n## Turn {number}\n")
        print("**Owner:**\n")
        for words in texts:
            print(f"> {words}")
        for key, label in PAIRS:
            turns = reports[key][1]
            print(f"\n### {label}")
            print(
                "\n".join(turns[number - 1]) if number <= len(turns) else "\n(not run)"
            )


main()
