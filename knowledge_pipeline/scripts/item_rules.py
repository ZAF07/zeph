import re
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
    problems += version_problems(item["version"], item["item"].get("type", ""))
    source_keys, source_problems = sources_problems(item["sources"])
    problems += source_problems
    problems += claims_problems(item["claims"], source_keys)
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
