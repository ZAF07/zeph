import re
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from knowledge_pipeline.scripts.ledger import Ledger
from knowledge_pipeline.scripts.tiers import doi_from

SLUG = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
DIAGNOSIS_WORDS = ("disorder", "syndrome", "diagnosis", "psychosis", "depressive")
SHORT_TEXT_LIMIT = 300
MIN_INDICATORS = 3

FRAMEWORK_DOMAINS = ("psychology", "philosophy", "mindfulness")
ITEM_TYPES = ("construct", "mechanism", "practice", "concept")
CLAIM_TYPES = ("definition", "mechanism", "finding", "limitation")
EPISTEMIC_STATUSES = (
    "well_established",
    "supported",
    "emerging",
    "contested",
    "theoretical",
)
STANCES = ("supports", "contradicts", "qualifies")
SOURCE_TYPES = (
    "journal_article",
    "review",
    "meta_analysis",
    "book",
    "book_chapter",
    "guideline",
    "website",
)
ACCESS_LEVELS = ("open", "paywalled", "unknown")
PUBLICATION_STATUSES = ("published", "preprint")
TYPES_NEEDING_MECHANISM = ("construct", "mechanism")
MIN_DESCRIBED_WORDS = 6
MIN_SIGNS_ITS_WORKING = 3
SIGNS_ITS_WORKING_TYPES = ("practice",)
OPEN_QUESTION_STARTS = ("what", "how", "where", "when", "which", "who")
LINK_KINDS = {"pairs_with": "concept", "targets": "practice"}
LINKED_TO_TYPES = ("construct", "mechanism")
ORIGINS_AIMED_FOR = 2
UNDERSTAND_MOVES = (
    "Explain",
    "Reframe",
    "Challenge",
    "Observe",
    "Synthesise",
    "Get curious",
)
LITTLE_IS_KNOWN = "Little is known about how this develops"


@dataclass(frozen=True)
class TypedField:
    """The rules of one per-type field whose entries are small objects.

    Attributes:
        types: The item types that must have the field; no other may.
        named: The parts of each entry that need some text.
        described: The parts of each entry that need at least
            `MIN_DESCRIBED_WORDS` words, so none is a vague one-liner.
        min_entries: The fewest entries.
        max_entries: The most entries, or None for no limit.
        rests_on: The type of claim each entry names in `fact_check_id`
            ("finding" or "limitation"), or None if it names none.
        is_one_object: Whether the field is one object, not a list.
    """

    types: tuple[str, ...]
    named: tuple[str, ...]
    described: tuple[str, ...]
    min_entries: int = 1
    max_entries: int | None = None
    rests_on: str | None = None
    is_one_object: bool = False


TYPED_FIELDS = {
    "origins": TypedField(
        types=("construct", "mechanism"),
        named=("route",),
        described=("looked_like",),
        min_entries=0,
        rests_on="finding",
    ),
    "reflection_questions": TypedField(
        types=("concept",),
        named=("question",),
        described=("about",),
        min_entries=4,
        max_entries=6,
    ),
    "misreadings": TypedField(
        types=("concept",),
        named=(),
        described=("misreading", "correction"),
        min_entries=2,
    ),
    "steps": TypedField(
        types=("practice",),
        named=("how_long",),
        described=("do", "notice"),
        min_entries=2,
    ),
    "dose": TypedField(
        types=("practice",),
        named=("how_long", "how_often", "try_for"),
        described=(),
        rests_on="finding",
        is_one_object=True,
    ),
    "obstacles": TypedField(
        types=("practice",),
        named=("obstacle",),
        described=("feels_like", "way_through"),
        min_entries=2,
    ),
    "not_when": TypedField(
        types=("concept", "practice"),
        named=(),
        described=("situation", "why"),
        rests_on="limitation",
    ),
    "examples": TypedField(
        types=ITEM_TYPES,
        named=("move", "user", "bad"),
        described=("good", "why"),
        min_entries=3,
        max_entries=3,
    ),
    "look_alike_questions": TypedField(
        types=ITEM_TYPES,
        named=("question", "tells_apart_from"),
        described=(),
        min_entries=2,
        max_entries=4,
    ),
}


def item_problems(item: dict[str, Any]) -> list[str]:
    """Check an item JSON against the knowledge pipeline note's field rules.

    The shape is `templates/item.example.json`: `framework`, `item`,
    `version`, `sources` and `claims`.

    Args:
        item: The parsed `item.json`.

    Returns:
        One line per broken rule; empty when the item is fine.
    """
    problems: list[str] = []
    for key in ("framework", "item", "version", "sources", "claims"):
        if key not in item:
            problems.append(f"Missing top-level '{key}'.")
    if problems:
        return problems
    problems += framework_problems(item["framework"])
    problems += knowledge_item_problems(item["item"])
    item_type = item["item"].get("type", "")
    problems += version_problems(item["version"], item_type)
    source_keys, source_problems = sources_problems(item["sources"])
    problems += source_problems
    problems += claims_problems(item["claims"], source_keys)
    claim_types = {
        claim.get("fact_check_id"): claim.get("type") for claim in item["claims"]
    }
    problems += typed_fields_problems(item["version"], item_type, claim_types)
    used = {
        evidence.get("source")
        for claim in item["claims"]
        for evidence in claim.get("evidence", [])
    }
    for unused in sorted(source_keys - used):
        problems.append(f"Source '{unused}' is never cited by a claim.")
    return problems


def framework_problems(framework: dict[str, Any]) -> list[str]:
    """Check the framework block.

    Args:
        framework: `slug`, `name`, `domain` and optional texts.

    Returns:
        The broken rules.
    """
    problems = required_texts(framework, ("slug", "name"), "framework")
    if not SLUG.match(framework.get("slug", "")):
        problems.append("framework.slug must be lowercase kebab-case.")
    problems += enum_problem(framework, "domain", FRAMEWORK_DOMAINS, "framework")
    return problems


def knowledge_item_problems(knowledge_item: dict[str, Any]) -> list[str]:
    """Check the item block: slug, name and type, and that it is no diagnosis.

    Args:
        knowledge_item: `slug`, `name`, `type`.

    Returns:
        The broken rules.
    """
    problems = required_texts(knowledge_item, ("slug", "name"), "item")
    slug = knowledge_item.get("slug", "")
    if not SLUG.match(slug):
        problems.append("item.slug must be lowercase kebab-case.")
    problems += enum_problem(knowledge_item, "type", ITEM_TYPES, "item")
    named = f"{slug} {knowledge_item.get('name', '')}".lower()
    for word in DIAGNOSIS_WORDS:
        if word in named:
            problems.append(f"item looks like a clinical diagnosis ('{word}').")
    return problems


def version_problems(version: dict[str, Any], item_type: str) -> list[str]:
    """Check the version block's content fields.

    Args:
        version: definition, explanation, mechanism, components, indicators,
            applicability, limitations, aliases and content.
        item_type: The item's type; constructs and mechanisms need a mechanism.

    Returns:
        The broken rules.
    """
    problems = required_texts(version, ("definition", "explanation"), "version")
    if item_type in TYPES_NEEDING_MECHANISM and not text_of(version, "mechanism"):
        problems.append(f"version.mechanism is required for a {item_type}.")
    indicators = version.get("indicators", [])
    if not is_text_list(indicators) or len(indicators) < MIN_INDICATORS:
        problems.append(
            f"version.indicators needs at least {MIN_INDICATORS} non-empty strings."
        )
    limitations = version.get("limitations")
    if not is_text_list(limitations) or not limitations:
        problems.append("version.limitations needs at least 1 non-empty string.")
    for key in ("applicability", "aliases"):
        if not is_text_list(version.get(key, [])):
            problems.append(f"version.{key} must be a list of strings.")
    components = version.get("components", [])
    if not isinstance(components, list) or not all(
        isinstance(part, dict)
        and text_of(part, "name")
        and text_of(part, "description")
        for part in components
    ):
        problems.append("version.components must be a list of {name, description}.")
    if not isinstance(version.get("content", {}), dict):
        problems.append("version.content must be an object.")
    return problems


def typed_fields_problems(
    version: dict[str, Any], item_type: str, claim_types: Mapping[str, str]
) -> list[str]:
    """Check the per-type fields: there for their types, deep enough, nowhere else.

    The rules and minimums are item-craft's: `TYPED_FIELDS` for the fields
    made of small objects, and `signs_its_working`, a list of sentences.

    Args:
        version: The version block.
        item_type: The item's type.
        claim_types: The type of each of the item's claims, by its
            `fact_check_id`.

    Returns:
        The broken rules.
    """
    problems: list[str] = []
    for field, rule in TYPED_FIELDS.items():
        name = f"version.{field}"
        value = version.get(field)
        if item_type not in rule.types:
            if value is not None:
                problems.append(f"{name} is not allowed for a {item_type}.")
            continue
        if rule.is_one_object:
            if not isinstance(value, dict):
                problems.append(f"{name} is required for a {item_type}: one object.")
                continue
            entries = [(name, value)]
        else:
            if not isinstance(value, list) or not all(
                isinstance(entry, dict) for entry in value
            ):
                problems.append(
                    f"{name} is required for a {item_type}: a list of objects."
                )
                continue
            problems += entry_count_problems(name, len(value), rule)
            entries = [(f"{name}[{index}]", entry) for index, entry in enumerate(value)]
        for entry_name, entry in entries:
            problems += entry_problems(entry_name, entry, rule, claim_types)
    for index, asked in enumerate(version.get("reflection_questions") or []):
        if isinstance(asked, dict) and item_type == "concept":
            problems += open_question_problems(
                f"version.reflection_questions[{index}].question",
                text_of(asked, "question"),
            )
    for index, asked in enumerate(version.get("look_alike_questions") or []):
        if isinstance(asked, dict):
            problems += open_question_problems(
                f"version.look_alike_questions[{index}].question",
                text_of(asked, "question"),
            )
    problems += example_move_problems(version)
    problems += signs_its_working_problems(version, item_type)
    problems += few_origins_problems(version, item_type)
    return problems


def example_move_problems(version: dict[str, Any]) -> list[str]:
    """Check each example is on its own Understand Move.

    The examples show the Understand Stage Planner how to use the item, so
    each is on a Move that stage plans (`UNDERSTAND_MOVES`), and no two on
    the same one.

    Args:
        version: The version block.

    Returns:
        The broken rules; none for a missing Move, reported elsewhere.
    """
    examples = version.get("examples")
    if not isinstance(examples, list):
        return []
    problems: list[str] = []
    moves = [
        text_of(example, "move") for example in examples if isinstance(example, dict)
    ]
    for index, move in enumerate(moves):
        if move and move not in UNDERSTAND_MOVES:
            problems.append(
                f"version.examples[{index}].move is '{move}', not one of "
                f"{', '.join(UNDERSTAND_MOVES)}."
            )
    named_moves = [move for move in moves if move]
    if len(set(named_moves)) < len(named_moves):
        problems.append(
            "version.examples: each example needs its own Move; two share one."
        )
    return problems


def few_origins_problems(version: dict[str, Any], item_type: str) -> list[str]:
    """Check an item with fewer than two origins tells Zeph little is known.

    Fewer than `ORIGINS_AIMED_FOR` origins is allowed only when the evidence
    holds no more. A limitation must then say `LITTLE_IS_KNOWN`, so Zeph
    never makes up where the pattern came from.

    Args:
        version: The version block.
        item_type: The item's type.

    Returns:
        A problem if the origins are few and no limitation says so.
    """
    origins = version.get("origins")
    if item_type not in TYPED_FIELDS["origins"].types or not isinstance(origins, list):
        return []
    if len(origins) >= ORIGINS_AIMED_FOR:
        return []
    limitations = version.get("limitations") or []
    if any(
        isinstance(limitation, str) and LITTLE_IS_KNOWN.lower() in limitation.lower()
        for limitation in limitations
    ):
        return []
    return [
        f"version.origins has {len(origins)} entries: version.limitations must say "
        f"'{LITTLE_IS_KNOWN}', so Zeph never makes up where it came from."
    ]


def entry_count_problems(name: str, count: int, rule: TypedField) -> list[str]:
    """Check a per-type field has neither too few nor too many entries.

    Args:
        name: How to name the field in a problem.
        count: How many entries it has.
        rule: The field's rules.

    Returns:
        A problem if the count is outside the field's range.
    """
    if count < rule.min_entries:
        return [f"{name} needs at least {rule.min_entries} entries; it has {count}."]
    if rule.max_entries is not None and count > rule.max_entries:
        return [f"{name} takes at most {rule.max_entries} entries; it has {count}."]
    return []


def entry_problems(
    name: str, entry: dict[str, Any], rule: TypedField, claim_types: Mapping[str, str]
) -> list[str]:
    """Check one entry of a per-type field has every part, deep enough.

    Args:
        name: How to name the entry in a problem.
        entry: The entry.
        rule: Its field's rules.
        claim_types: The type of each of the item's claims, by its
            `fact_check_id`.

    Returns:
        The broken rules.
    """
    problems = required_texts(entry, rule.named, name)
    for part in rule.described:
        words = len(text_of(entry, part).split())
        if words < MIN_DESCRIBED_WORDS:
            problems.append(
                f"{name}.{part} needs at least {MIN_DESCRIBED_WORDS} words; "
                f"it has {words}."
            )
    allowed = {*rule.named, *rule.described}
    if rule.rests_on is not None:
        allowed.add("fact_check_id")
        claim_id = str(entry.get("fact_check_id"))
        claim_type = claim_types.get(claim_id)
        if claim_type is None:
            problems.append(
                f"{name}.fact_check_id is '{claim_id}', not one of the item's claims."
            )
        elif claim_type != rule.rests_on:
            problems.append(
                f"{name}.fact_check_id is '{claim_id}', a {claim_type} claim; "
                f"it must name a {rule.rests_on} claim."
            )
    for extra in sorted(set(entry) - allowed):
        problems.append(f"{name}.{extra} is not a part of this field.")
    return problems


def open_question_problems(name: str, question: str) -> list[str]:
    """Check a reflection question is open: an open first word, ends in "?".

    Args:
        name: How to name the question in a problem.
        question: The question.

    Returns:
        The broken rules; none for a blank question, reported elsewhere.
    """
    if not question:
        return []
    problems: list[str] = []
    if not question.endswith("?"):
        problems.append(f"{name} must end with a question mark.")
    first_word = re.split(r"['’]", question.split()[0].lower().strip(","))[0]
    if first_word not in OPEN_QUESTION_STARTS:
        problems.append(
            f"{name} starts with '{first_word}'; an open question starts with "
            f"one of: {', '.join(OPEN_QUESTION_STARTS)}."
        )
    return problems


def signs_its_working_problems(version: dict[str, Any], item_type: str) -> list[str]:
    """Check a practice's signs it's working, and that no other type has any.

    Args:
        version: The version block.
        item_type: The item's type.

    Returns:
        The broken rules.
    """
    name = "version.signs_its_working"
    signs = version.get("signs_its_working")
    if item_type not in SIGNS_ITS_WORKING_TYPES:
        return (
            [f"{name} is not allowed for a {item_type}."] if signs is not None else []
        )
    if (
        not isinstance(signs, list)
        or not is_text_list(signs)
        or len(signs) < MIN_SIGNS_ITS_WORKING
    ):
        return [
            f"{name} is required for a {item_type}: at least "
            f"{MIN_SIGNS_ITS_WORKING} sentences."
        ]
    return [
        f"{name}[{index}] needs at least {MIN_DESCRIBED_WORDS} words."
        for index, sign in enumerate(signs)
        if len(sign.split()) < MIN_DESCRIBED_WORDS
    ]


def link_problems(item: dict[str, Any], item_types: Mapping[str, str]) -> list[str]:
    """Check the `links` block: right kind for the type, to items that exist.

    A concept may list `pairs_with` and a practice `targets`; each slug
    must be a construct or mechanism that exists.

    Args:
        item: The parsed `item.json`.
        item_types: The type of every item that exists (in `items/` or the
            database), by slug.

    Returns:
        The broken rules.
    """
    links = item.get("links", {})
    if not isinstance(links, dict):
        return ["links must be an object with 'pairs_with' and 'targets'."]
    knowledge_item = item.get("item", {})
    item_type, own_slug = knowledge_item.get("type", ""), knowledge_item.get("slug")
    problems: list[str] = []
    for kind in sorted(set(links) - set(LINK_KINDS)):
        problems.append(f"links.{kind} is not a kind of link.")
    for kind, linking_type in LINK_KINDS.items():
        slugs = links.get(kind, [])
        if not is_text_list(slugs):
            problems.append(f"links.{kind} must be a list of slugs.")
            continue
        if slugs and item_type != linking_type:
            problems.append(
                f"links.{kind} is not allowed for a {item_type}; only a "
                f"{linking_type} has it."
            )
            continue
        for slug in slugs:
            if slug == own_slug:
                problems.append(f"links.{kind} links the item to itself.")
            elif slug not in item_types:
                problems.append(
                    f"links.{kind} names '{slug}', which is not in items/ or "
                    "the database."
                )
            elif item_types[slug] not in LINKED_TO_TYPES:
                problems.append(
                    f"links.{kind} names '{slug}', a {item_types[slug]}; a link "
                    "must point to a construct or mechanism."
                )
    return problems


def sources_problems(sources: list[dict[str, Any]]) -> tuple[set[str], list[str]]:
    """Check the sources list.

    Args:
        sources: Each with `key`, `title`, `publication_year`, `type`, `url`
            and optional `doi`, `authors`, `publisher`, `access_level`,
            `publication_status`, `metadata`.

    Returns:
        The source keys, and the broken rules.
    """
    problems: list[str] = []
    keys: set[str] = set()
    dois: set[str] = set()
    if not sources:
        problems.append("sources is empty.")
    for index, source in enumerate(sources):
        name = f"sources[{source.get('key', index)}]"
        problems += required_texts(source, ("key", "title", "url"), name)
        key = source.get("key", "")
        if key in keys:
            problems.append(f"{name}: key used twice.")
        keys.add(key)
        if not isinstance(source.get("publication_year"), int):
            problems.append(f"{name}.publication_year must be a whole number.")
        problems += enum_problem(source, "type", SOURCE_TYPES, name)
        problems += enum_problem(source, "access_level", ACCESS_LEVELS, name, "unknown")
        if source.get("publication_status") == "retracted":
            problems.append(f"{name}: a retracted source is never cited.")
        else:
            problems += enum_problem(
                source, "publication_status", PUBLICATION_STATUSES, name, "published"
            )
        doi = source.get("doi")
        if doi:
            if doi_from(doi) != doi.lower():
                problems.append(f"{name}.doi must be a bare DOI, e.g. 10.1037/xyz.")
            if doi.lower() in dois:
                problems.append(f"{name}: DOI used twice.")
            dois.add(doi.lower())
    return keys, problems


def claims_problems(claims: list[dict[str, Any]], source_keys: set[str]) -> list[str]:
    """Check the claims and their evidence.

    Args:
        claims: Each with `fact_check_id`, `type`, `statement`,
            `epistemic_status`, optional `scope` and `limitations`, and
            `evidence`.
        source_keys: The keys in `sources`.

    Returns:
        The broken rules.
    """
    problems: list[str] = []
    types = {claim.get("type") for claim in claims}
    for needed in ("definition", "limitation"):
        if needed not in types:
            problems.append(f"Needs at least 1 '{needed}' claim.")
    for index, claim in enumerate(claims):
        name = f"claims[{claim.get('fact_check_id', index)}]"
        problems += required_texts(claim, ("fact_check_id", "statement"), name)
        if len(text_of(claim, "statement")) >= SHORT_TEXT_LIMIT:
            problems.append(f"{name}.statement must be under {SHORT_TEXT_LIMIT} chars.")
        problems += enum_problem(claim, "type", CLAIM_TYPES, name)
        problems += enum_problem(claim, "epistemic_status", EPISTEMIC_STATUSES, name)
        if not is_text_list(claim.get("limitations", [])):
            problems.append(f"{name}.limitations must be a list of strings.")
        evidence_list = claim.get("evidence", [])
        if not any(evidence.get("stance") == "supports" for evidence in evidence_list):
            problems.append(f"{name}: needs at least 1 evidence row that supports it.")
        for evidence in evidence_list:
            problems += enum_problem(evidence, "stance", STANCES, f"{name}.evidence")
            if evidence.get("source") not in source_keys:
                problems.append(
                    f"{name}.evidence cites '{evidence.get('source')}', not in sources."
                )
            if not text_of(evidence, "source_locator"):
                problems.append(f"{name}.evidence needs a source_locator.")
            excerpt = evidence.get("source_excerpt") or ""
            if len(excerpt) >= SHORT_TEXT_LIMIT:
                problems.append(
                    f"{name}.evidence.source_excerpt must be under "
                    f"{SHORT_TEXT_LIMIT} chars."
                )
    return problems


def known_framework_problems(
    framework: dict[str, Any], known_frameworks: list[dict[str, Any]]
) -> list[str]:
    """Check the framework block is a copy of one in `frameworks.json`.

    The loader reuses a framework by slug and never edits it, so a block
    that differs would be silently ignored; this makes the difference loud.

    Args:
        framework: The JSON's `framework` block.
        known_frameworks: The entries of `frameworks.json`.

    Returns:
        A problem if the slug is unknown or the block differs.
    """
    slug = framework.get("slug")
    known = next((entry for entry in known_frameworks if entry["slug"] == slug), None)
    if known is None:
        return [f"framework '{slug}' is not in frameworks.json."]
    if known != framework:
        return [
            f"framework '{slug}' differs from frameworks.json; copy its block exactly."
        ]
    return []


def ledger_problems(item: dict[str, Any], ledger: Ledger) -> list[str]:
    """Check every claim is one the fact-check cleared, as it cleared it.

    Each claim's `fact_check_id` must be green-lit, with the same kind and
    epistemic status, and each of its evidence sources must be one the
    ledger cites for that claim (matched by DOI, else URL).

    Args:
        item: The parsed `item.json`.
        ledger: The parsed `fact-check.md`.

    Returns:
        The mismatches.
    """
    problems: list[str] = []
    sources = {source.get("key"): source for source in item.get("sources", [])}
    for claim in item.get("claims", []):
        claim_id = claim.get("fact_check_id", "")
        ledger_claim = ledger.claim(claim_id)
        if ledger_claim is None or claim_id not in ledger.green_light:
            problems.append(f"{claim_id}: not green-lit in fact-check.md.")
            continue
        if claim.get("type") != ledger_claim.fields.get("Kind"):
            problems.append(f"{claim_id}: type differs from the ledger's Kind.")
        if claim.get("epistemic_status") != ledger_claim.fields.get("Epistemic status"):
            problems.append(f"{claim_id}: epistemic_status differs from the ledger.")
        cited = {source_identity(source.url) for source in ledger_claim.sources}
        for evidence in claim.get("evidence", []):
            source = sources.get(evidence.get("source"), {})
            identity = (source.get("doi") or "").lower() or source_identity(
                source.get("url", "")
            )
            if identity not in cited:
                problems.append(
                    f"{claim_id}: source '{evidence.get('source')}' is not one the "
                    "ledger cites for this claim."
                )
    return problems


def source_identity(url: str) -> str:
    """Name a source the same way whether it is cited by DOI link or URL.

    Args:
        url: A URL or DOI.

    Returns:
        The DOI if it has one, else the URL without scheme, `www.` or a
        trailing slash.
    """
    doi = doi_from(url)
    if doi is not None:
        return doi
    bare = re.sub(r"^https?://(www\.)?", "", url.strip().lower())
    return bare.rstrip("/")


def required_texts(
    block: dict[str, Any], keys: tuple[str, ...], name: str
) -> list[str]:
    """List the required text fields that are missing or blank.

    Args:
        block: The JSON object.
        keys: The fields that must hold text.
        name: How to name the block in a problem.

    Returns:
        One problem per missing field.
    """
    return [f"{name}.{key} is required." for key in keys if not text_of(block, key)]


def enum_problem(
    block: dict[str, Any],
    key: str,
    allowed: tuple[str, ...],
    name: str,
    default: str | None = None,
) -> list[str]:
    """Check a field holds one of its enum's values.

    Args:
        block: The JSON object.
        key: The field.
        allowed: Its enum values.
        name: How to name the block in a problem.
        default: The value used when the field is left out, or None if it is
            required.

    Returns:
        A problem if the value is not allowed.
    """
    value = block.get(key, default)
    if value in allowed:
        return []
    return [f"{name}.{key} is '{value}', not one of {allowed}."]


def text_of(block: dict[str, Any], key: str) -> str:
    """Read a field as stripped text.

    Args:
        block: The JSON object.
        key: The field.

    Returns:
        The text, or "" if it is missing or not text.
    """
    value = block.get(key)
    return value.strip() if isinstance(value, str) else ""


def is_text_list(value: Any) -> bool:
    """Whether a value is a list of non-empty strings.

    Args:
        value: Anything from the JSON.

    Returns:
        True for a list whose every entry is a non-empty string.
    """
    return isinstance(value, list) and all(
        isinstance(entry, str) and entry.strip() for entry in value
    )
