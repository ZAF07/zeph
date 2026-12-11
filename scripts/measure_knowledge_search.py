"""Measure how well knowledge search tells the approved items apart.

Scores every approved item (`src/companion/seed/approved_knowledge/items`)
with the real embedder against the cases in
`scripts/knowledge_search_cases.yaml`, and prints pass or fail per case and
the score gap. No database. Only the meaning search is measured: the word
search needs Postgres.

`--check catalog` runs the Knowledge Fit Check as the app does now
(knowledge-led-replies issue 02): the model reads a card for every item
(`knowledge_cards.build_card`) and what the User is going through, and picks
what fits. `--check top` shows it only the search's best `--pool` matches, the
old Casual path, to compare. Both make one real model call per Casual case
(OpenRouter, from `.env`), so they cost a little money; the rest is free.
`--cards` prints the cards' size (free).

    uv run python -m scripts.measure_knowledge_search
    uv run python -m scripts.measure_knowledge_search --stand-out 4 --bar 60
    uv run python -m scripts.measure_knowledge_search --embed applicability
    uv run python -m scripts.measure_knowledge_search --model BAAI/bge-base-en-v1.5
    uv run python -m scripts.measure_knowledge_search --check top --stand-out 6
    uv run python -m scripts.measure_knowledge_search --check catalog
    uv run python -m scripts.measure_knowledge_search --cards

Loading the model takes a few seconds, so this is not part of `pytest`.
"""

import argparse
import json
import sys
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from uuid import uuid4

import numpy as np
import yaml

from companion.adapters.fastembed.embedder import DEFAULT_MODEL, FastEmbedEmbedder
from companion.adapters.postgres.approved_knowledge import version_search_text
from companion.config import Settings
from companion.core.knowledge_cards import KnowledgeCard, build_card
from companion.core.knowledge_fit_check import describe_for_fit_check, read_fit_check
from companion.core.knowledge_retrieval import fit_search_text
from companion.core.models import (
    ChatLine,
    ChatRole,
    KnowledgeEntry,
    KnowledgeType,
)
from companion.core.ports import ChatModel
from companion.core.stage_knowledge import stage_search_text
from companion.main import build_chat_model

ITEMS_FOLDER = Path("src/companion/seed/approved_knowledge/items")
CASES_FILE = Path("scripts/knowledge_search_cases.yaml")
SEED_SETTINGS_FILE = Path("src/companion/seed/platform_settings.yaml")
CASUAL_SHOWN = 3
FORMULATION_SHOWN = 5
STAGE_SHOWN = 2
FORMULATION_TYPES = ("construct", "mechanism")
ON_TOPIC_SHARE_TO_PASS = 0.8


@dataclass(frozen=True)
class Item:
    """One approved item, ready to score.

    Attributes:
        name: Its name.
        type: Its knowledge type, e.g. "mechanism".
        vector: Its embedded search text, unit length.
        entry: It as a published entry, for the Fit Check.
    """

    name: str
    type: str
    vector: Any
    entry: KnowledgeEntry


@dataclass(frozen=True)
class Scored:
    """An item's closeness to one search text.

    Attributes:
        name: The item's name.
        type: Its knowledge type.
        closeness: Cosine similarity, from -1 to 1.
        entry: It as a published entry.
    """

    name: str
    type: str
    closeness: float
    entry: KnowledgeEntry


@dataclass(frozen=True)
class Outcome:
    """What one case found and whether it passed.

    Attributes:
        name: The case's name.
        kind: "off_topic", "on_topic" or "guard".
        found: The items found, best first.
        passed: Whether the case passed.
        notes: Why it failed, or what was missed.
        average: The average closeness of every item to the search text.
        best: The best closeness of any item.
    """

    name: str
    kind: str
    found: list[Scored]
    passed: bool
    notes: list[str] = field(default_factory=list)
    average: float = 0.0
    best: float = 0.0


def item_text(item: dict[str, Any], embed: str) -> str:
    """Write the text an item is embedded by.

    Args:
        item: The approved item JSON.
        embed: "search" for today's search text (name, aliases,
            definition, mechanism, indicators), "applicability" for its
            name and "When it fits" lines.

    Returns:
        The text to embed.
    """
    if embed == "applicability":
        return "\n".join([item["item"]["name"], *item["version"]["applicability"]])
    return version_search_text(item)


def unit(vector: Sequence[float]) -> Any:
    """Scale a vector to unit length.

    Args:
        vector: The vector.

    Returns:
        It as a numpy array of length 1.
    """
    array = np.asarray(vector, dtype=float)
    return array / np.linalg.norm(array)


def score(query: Any, items: Sequence[Item]) -> list[Scored]:
    """Score every item against a search vector, closest first.

    Args:
        query: The embedded search text, unit length.
        items: The items.

    Returns:
        Each item with its closeness, closest first.
    """
    scored = [
        Scored(item.name, item.type, float(query @ item.vector), item.entry)
        for item in items
    ]
    return sorted(scored, key=lambda found: -found.closeness)


def average_closeness(scored: Sequence[Scored]) -> float:
    """Average the closeness of every scored item.

    Args:
        scored: The scored items.

    Returns:
        The mean closeness; 0 for none.
    """
    return sum(found.closeness for found in scored) / len(scored) if scored else 0.0


def casual_found(
    scored: Sequence[Scored], bar_percent: int, stand_out_points: int, limit: int
) -> list[Scored]:
    """List what the Casual meaning search finds.

    Args:
        scored: Every item, closest first.
        bar_percent: The closeness bar, e.g. 60.
        stand_out_points: How far above the average an item must score.
        limit: The most items to keep.

    Returns:
        At most `limit` items past both the bar and the stand-out check,
        closest first.
    """
    floor = max(
        bar_percent / 100,
        average_closeness(scored) + stand_out_points / 100
        if stand_out_points > 0
        else 0.0,
    )
    return [found for found in scored if found.closeness >= floor][:limit]


def entry_from_item(item: dict[str, Any]) -> KnowledgeEntry:
    """Read an approved item as a published entry, for the Fit Check.

    Args:
        item: The approved item JSON.

    Returns:
        The entry, with the fields the Fit Check reads.
    """
    version = item["version"]
    return KnowledgeEntry(
        version_id=uuid4(),
        slug=item["item"]["slug"],
        name=item["item"]["name"],
        type=KnowledgeType(item["item"]["type"]),
        version=1,
        framework=None,
        definition=version["definition"],
        explanation=version.get("explanation", ""),
        mechanism=version.get("mechanism"),
        applicability=tuple(version.get("applicability", [])),
    )


def fit_check(
    chat_model: ChatModel, case: dict[str, Any], pool: Sequence[Scored]
) -> list[Scored]:
    """Ask the Fit Check, with the seed prompt and model, which items fit.

    Args:
        chat_model: The real chat model.
        case: The Casual case.
        pool: The items it is shown, best match first.

    Returns:
        The items it kept, best first; none for an empty pool or an answer
        that can't be read.
    """
    if not pool:
        return []
    seed = yaml.safe_load(SEED_SETTINGS_FILE.read_text("utf-8"))
    answer = chat_model.generate(
        model=seed["knowledge_fit_check_model"],
        thinking=bool(seed["knowledge_fit_check_thinking"]),
        instructions=seed["knowledge_fit_check_prompt"],
        history=[
            ChatLine(
                role=ChatRole.USER,
                text=describe_for_fit_check(
                    case.get("means", ""),
                    case.get("earlier", []),
                    case["texts"],
                    [
                        KnowledgeCard(found.entry, build_card(found.entry))
                        for found in pool
                    ],
                ),
            )
        ],
        retry_count=1,
    )
    numbers = read_fit_check(answer.text, len(pool)) or []
    return [pool[number - 1] for number in numbers]


def judge_casual(
    case: dict[str, Any], found: Sequence[Scored]
) -> tuple[bool, list[str]]:
    """Judge a Casual case against the pass bar.

    An off-topic case passes when nothing is found. An on-topic case passes
    when a should-find item is found and no must-not-find item is.

    Args:
        case: The case, with `should_find` and `must_not_find`.
        found: What the search found.

    Returns:
        Whether it passed, and why not.
    """
    names = [item.name for item in found]
    if not case.get("should_find"):
        return (not names, [f"found {names}"] if names else [])
    notes: list[str] = []
    bad = [name for name in names if name in case.get("must_not_find", [])]
    if bad:
        notes.append(f"must-not-find shown: {bad}")
    if not any(name in case["should_find"] for name in names):
        notes.append("no should-find item in the top 3")
    return (not notes, notes)


def judge_guard(
    expected: Sequence[str], found: Sequence[Scored]
) -> tuple[bool, list[str]]:
    """Judge a guard case: it must still find what it found before.

    Args:
        expected: The names it found with today's search.
        found: What it finds now.

    Returns:
        Whether every expected item is still found, and which are missed.
    """
    names = {item.name for item in found}
    missed = [name for name in expected if name not in names]
    return (not missed, [f"missed {missed}"] if missed else [])


def pass_bar(outcomes: Sequence[Outcome]) -> tuple[bool, list[str]]:
    """Check the pass bar over all cases (issue 07, G5).

    Args:
        outcomes: Every case's outcome.

    Returns:
        Whether the bar passes, and a line per rule.
    """
    off = [outcome for outcome in outcomes if outcome.kind == "off_topic"]
    on = [outcome for outcome in outcomes if outcome.kind == "on_topic"]
    guards = [outcome for outcome in outcomes if outcome.kind == "guard"]
    off_ok = all(outcome.passed for outcome in off)
    on_hits = sum(
        1 for outcome in on if "no should-find item in the top 3" not in outcome.notes
    )
    on_ok = not on or on_hits / len(on) >= ON_TOPIC_SHARE_TO_PASS
    clean = all(
        not any(note.startswith("must-not-find") for note in outcome.notes)
        for outcome in on
    )
    guards_ok = all(outcome.passed for outcome in guards)
    lines = [
        f"1. off-topic find nothing: {sum(o.passed for o in off)}/{len(off)}",
        f"2. on-topic with a should-find in top 3: {on_hits}/{len(on)} (need 80%)",
        f"3. no must-not-find in top 3: {'yes' if clean else 'no'}",
        f"4. guards still find it: {sum(o.passed for o in guards)}/{len(guards)}",
    ]
    return (off_ok and on_ok and clean and guards_ok, lines)


def load_items(embedder: Any, embed: str) -> list[Item]:
    """Load and embed every approved item.

    Args:
        embedder: The real embedder.
        embed: Which text to embed (see `item_text`).

    Returns:
        The items, embedded.
    """
    items = [
        json.loads(path.read_text("utf-8"))
        for path in sorted(ITEMS_FOLDER.glob("*.json"))
    ]
    vectors = embedder.embed_passages([item_text(item, embed) for item in items])
    return [
        Item(
            item["item"]["name"],
            item["item"]["type"],
            unit(vector),
            entry_from_item(item),
        )
        for item, vector in zip(items, vectors, strict=True)
    ]


def run_case(
    case: dict[str, Any],
    items: Sequence[Item],
    embedder: Any,
    chat_model: ChatModel | None,
    args: argparse.Namespace,
) -> Outcome:
    """Search one case and judge it.

    Args:
        case: The case from the cases file.
        items: The embedded items.
        embedder: The real embedder.
        chat_model: The real chat model for `--check`; None without it.
        args: The command-line options.

    Returns:
        The case's outcome.
    """
    kind = case["kind"]
    if kind == "casual":
        text = fit_search_text(
            case.get("means", ""), case.get("earlier", []), case["texts"]
        ).meaning
        scored = score(unit(embedder.embed_query(text)), items)
        if chat_model is None:
            found = casual_found(scored, args.bar, args.stand_out, CASUAL_SHOWN)
        elif args.check == "catalog":
            found = fit_check(chat_model, case, scored)
        else:
            pool = casual_found(scored, args.bar, args.stand_out, args.pool)
            found = fit_check(chat_model, case, pool)
        passed, notes = judge_casual(case, found)
        kind = "on_topic" if case.get("should_find") else "off_topic"
    elif kind == "stage":
        text = stage_search_text(
            case["quotes"], case["texts"], case.get("change_goal", "")
        )
        scored = [
            found
            for found in score(unit(embedder.embed_query(text)), items)
            if found.type in case["types"]
        ]
        found = [f for f in scored if f.closeness >= args.bar / 100][:STAGE_SHOWN]
        passed, notes = judge_guard(case.get("expect", []), found)
        kind = "guard"
    else:
        scored = [
            found
            for found in score(unit(embedder.embed_query(case["text"])), items)
            if found.type in FORMULATION_TYPES
        ]
        found = scored[:FORMULATION_SHOWN]
        passed, notes = judge_guard(case.get("expect", []), found)
        kind = "guard"
    return Outcome(
        name=case["name"],
        kind=kind,
        found=found,
        passed=passed,
        notes=notes,
        average=average_closeness(scored),
        best=scored[0].closeness if scored else 0.0,
    )


def describe_cards(items: Sequence[Item]) -> str:
    """Write how big the Fit Check's cards are.

    Args:
        items: The items.

    Returns:
        The number of cards, words per card and words in all.
    """
    words = [len(build_card(item.entry).split()) for item in items]
    return (
        f"{len(words)} cards, {sum(words)} words in all, "
        f"median {sorted(words)[len(words) // 2]} words, most {max(words)}"
    )


def describe(outcome: Outcome) -> str:
    """Write one case's result as a line or two.

    Args:
        outcome: The case's outcome.

    Returns:
        Pass or fail, the gap between the best item and the average, what
        was found and why it failed.
    """
    found = ", ".join(f"{f.name} {f.closeness * 100:.1f}" for f in outcome.found)
    gap = (outcome.best - outcome.average) * 100
    line = (
        f"{'PASS' if outcome.passed else 'FAIL'} [{outcome.kind}] {outcome.name}: "
        f"avg {outcome.average * 100:.1f}, best {outcome.best * 100:.1f}, "
        f"gap {gap:.1f} -> {found or 'nothing'}"
    )
    return line + "".join(f"\n      {note}" for note in outcome.notes)


def main() -> int:
    """Run the measuring set and print the results.

    Returns:
        0 when the pass bar passes, else 1.
    """
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--bar", type=int, default=60, help="closeness bar, percent")
    parser.add_argument(
        "--stand-out", type=int, default=0, help="points above the average"
    )
    parser.add_argument(
        "--embed", choices=["search", "applicability"], default="search"
    )
    parser.add_argument(
        "--model", default=DEFAULT_MODEL, help="fastembed model, to try another"
    )
    parser.add_argument(
        "--check",
        choices=["none", "top", "catalog"],
        default="none",
        help="add the Knowledge Fit Check (one model call per Casual case)",
    )
    parser.add_argument(
        "--pool", type=int, default=10, help="matches the Fit Check reads, for top"
    )
    parser.add_argument(
        "--cards", action="store_true", help="print the cards' size and stop"
    )
    args = parser.parse_args()
    embedder = FastEmbedEmbedder(args.model)
    items = load_items(embedder, args.embed)
    if args.cards:
        print(describe_cards(items))
        return 0
    cases = yaml.safe_load(CASES_FILE.read_text("utf-8"))["cases"]
    chat_model = None if args.check == "none" else build_chat_model(Settings())
    outcomes = [run_case(case, items, embedder, chat_model, args) for case in cases]
    print(
        f"{len(items)} items, bar {args.bar}, stand-out {args.stand_out}, "
        f"embed {args.embed}, model {args.model}, check {args.check}, "
        f"pool {args.pool}"
    )
    for outcome in outcomes:
        print(describe(outcome))
    passed, lines = pass_bar(outcomes)
    print("\n".join(["", *lines, f"PASS BAR: {'met' if passed else 'not met'}"]))
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
