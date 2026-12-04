import re
from dataclasses import dataclass, field

from knowledge_pipeline.scripts.tiers import TierMap

CLAIM_HEADING = re.compile(r"^###\s+(FC-\d{3,})\s+[—–-]+\s+(.+?)\s*$")
FIELD_LINE = re.compile(r"^-\s+([A-Za-z ]+):\s*(.*?)\s*$")
SOURCE_LINE = re.compile(
    r"^\s+-\s+(T[1-6]|CONTAINER|UNKNOWN)\s*\|\s*(\S+)\s*\|\s*(.+)$"
)
CLAIM_ID = re.compile(r"FC-\d{3,}")
SECTION_HEADING = re.compile(r"^##\s+(.+?)\s*$")

KINDS = ("definition", "mechanism", "finding", "limitation")
VERDICTS = ("Solid", "Supported", "Contested", "Thin", "Myth")
CORROBORATIONS = ("independent", "same-origin", "none")
RULINGS = ("use", "use with hedge", "limitation only", "DO NOT USE")
EPISTEMIC_STATUSES = (
    "well_established",
    "supported",
    "emerging",
    "contested",
    "theoretical",
)
STATUSES_FOR_VERDICT = {
    "Solid": ("well_established",),
    "Supported": ("supported",),
    "Contested": ("contested",),
    "Thin": ("emerging", "theoretical"),
    "Myth": EPISTEMIC_STATUSES,
}
DO_NOT_USE = "DO NOT USE"
REQUIRED_FIELDS = ("Kind", "Verdict", "Epistemic status", "Corroboration", "Ruling")


@dataclass(frozen=True)
class LedgerSource:
    """One source line under a claim.

    Attributes:
        label: The tier the fact-checker wrote: "T1" to "T6", "CONTAINER" or
            "UNKNOWN".
        url: The source's URL (or DOI link).
        supports: What this source actually supports.
    """

    label: str
    url: str
    supports: str


@dataclass
class LedgerClaim:
    """One claim block in the ledger.

    Attributes:
        claim_id: Its permanent id, e.g. "FC-001".
        statement: The claim as it may be stated.
        fields: Its `- Key: value` lines, by key.
        sources: Its source lines.
    """

    claim_id: str
    statement: str
    fields: dict[str, str] = field(default_factory=dict)
    sources: list[LedgerSource] = field(default_factory=list)

    @property
    def is_usable(self) -> bool:
        """Whether the ruling lets the item writer use it."""
        return self.fields.get("Ruling") != DO_NOT_USE


@dataclass
class Ledger:
    """A parsed `fact-check.md`.

    Attributes:
        claims: The claim blocks, in order.
        green_light: The ids listed under "## Green-Light".
        malformed_lines: Lines inside a claim block that could not be read.
    """

    claims: list[LedgerClaim]
    green_light: list[str]
    malformed_lines: list[str]

    def claim(self, claim_id: str) -> LedgerClaim | None:
        """Find a claim by id.

        Args:
            claim_id: e.g. "FC-001".

        Returns:
            The claim, or None if the ledger has no such id.
        """
        return next((c for c in self.claims if c.claim_id == claim_id), None)


@dataclass
class AuditResult:
    """What the audit found.

    Attributes:
        fails: Problems that block the gate.
        warns: Problems that need a sentence of explanation, not a fix.
    """

    fails: list[str] = field(default_factory=list)
    warns: list[str] = field(default_factory=list)

    @property
    def passed(self) -> bool:
        """Whether the gate is open."""
        return not self.fails


def parse_ledger(text: str) -> Ledger:
    """Read a fact-check ledger in the shape the fact-checker agent writes.

    Claim blocks start `### FC-001 — statement` and hold `- Key: value`
    lines; sources sit under `- Sources:` as `  - T1 | <url> | <supports>`.
    The ids under `## Green-Light` are the binding set.

    Args:
        text: The contents of `fact-check.md`.

    Returns:
        The parsed ledger.
    """
    claims: list[LedgerClaim] = []
    green_light: list[str] = []
    malformed: list[str] = []
    section = ""
    current: LedgerClaim | None = None
    for line in text.splitlines():
        heading = SECTION_HEADING.match(line)
        if heading and not line.startswith("###"):
            section = heading.group(1).strip()
            current = None
            continue
        if section == "Green-Light":
            green_light.extend(CLAIM_ID.findall(line))
            continue
        claim_heading = CLAIM_HEADING.match(line)
        if claim_heading:
            current = LedgerClaim(claim_heading.group(1), claim_heading.group(2))
            claims.append(current)
            continue
        if current is None or not line.strip():
            continue
        source_line = SOURCE_LINE.match(line)
        if source_line:
            current.sources.append(
                LedgerSource(
                    source_line.group(1),
                    source_line.group(2).strip("<>"),
                    source_line.group(3).strip(),
                )
            )
            continue
        field_line = FIELD_LINE.match(line)
        if field_line:
            current.fields[field_line.group(1).strip()] = field_line.group(2)
        elif line.startswith("  "):
            continue
        else:
            malformed.append(f"{current.claim_id}: {line.strip()}")
    return Ledger(claims, green_light, malformed)


def audit_ledger(ledger: Ledger, tier_map: TierMap) -> AuditResult:
    """Check a ledger against the evidence rules in the source-tiering skill.

    Args:
        ledger: The parsed ledger.
        tier_map: Looks up each source's real tier.

    Returns:
        The fails and warns. The gate is open only with no fails.
    """
    result = AuditResult()
    if not ledger.claims:
        result.fails.append("The ledger has no claim blocks.")
    for line in ledger.malformed_lines:
        result.fails.append(f"Unreadable line in {line}")
    seen: set[str] = set()
    for claim in ledger.claims:
        if claim.claim_id in seen:
            result.fails.append(f"{claim.claim_id}: the id is used twice.")
        seen.add(claim.claim_id)
        audit_claim(claim, tier_map, result)
    audit_green_light(ledger, result)
    return result


def audit_claim(claim: LedgerClaim, tier_map: TierMap, result: AuditResult) -> None:
    """Check one claim block and add what is wrong to the result.

    Args:
        claim: The claim block.
        tier_map: Looks up each source's real tier.
        result: Collects the fails and warns.
    """
    name = claim.claim_id
    for required in REQUIRED_FIELDS:
        if not claim.fields.get(required):
            result.fails.append(f"{name}: missing '{required}'.")
    allowed = {
        "Kind": KINDS,
        "Verdict": VERDICTS,
        "Epistemic status": EPISTEMIC_STATUSES,
        "Corroboration": CORROBORATIONS,
        "Ruling": RULINGS,
    }
    for key, values in allowed.items():
        value = claim.fields.get(key)
        if value and value not in values:
            result.fails.append(f"{name}: '{key}' is '{value}', not one of {values}.")
    if not claim.sources:
        result.fails.append(f"{name}: no sources.")
    tiers = source_tiers(claim, tier_map, result)
    if not claim.is_usable:
        return
    verdict = claim.fields.get("Verdict", "")
    status = claim.fields.get("Epistemic status", "")
    kind = claim.fields.get("Kind", "")
    if not any(tier <= 2 for tier in tiers):
        result.fails.append(f"{name}: a usable claim needs a T1 or T2 source.")
    if kind == "finding" and 1 not in tiers:
        result.fails.append(f"{name}: a finding needs a T1 source (a study).")
    if verdict == "Solid" and (
        claim.fields.get("Corroboration") != "independent" or len(claim.sources) < 2
    ):
        result.fails.append(
            f"{name}: 'Solid' needs 2+ sources with independent corroboration."
        )
    if verdict in STATUSES_FOR_VERDICT and status not in STATUSES_FOR_VERDICT[verdict]:
        result.fails.append(
            f"{name}: verdict '{verdict}' allows epistemic status "
            f"{STATUSES_FOR_VERDICT[verdict]}, not '{status}'."
        )
    ruling = claim.fields.get("Ruling")
    if verdict == "Myth" and ruling != "limitation only":
        result.fails.append(f"{name}: a Myth is ruled 'limitation only' or DO NOT USE.")
    if ruling == "limitation only" and kind != "limitation":
        result.fails.append(f"{name}: 'limitation only' needs Kind 'limitation'.")
    if (
        kind in ("definition", "mechanism")
        and claim.fields.get("Corroboration") == "same-origin"
    ):
        result.warns.append(f"{name}: {kind} claim rests on same-origin sources.")


def source_tiers(
    claim: LedgerClaim, tier_map: TierMap, result: AuditResult
) -> list[int]:
    """Check each source's written tier against the map.

    A container or unknown source counts only by the tier the fact-checker
    wrote, and only when the map does not contradict it; an unknown one is
    a warn, since it must be classified in Notes and added to the map.

    Args:
        claim: The claim block.
        tier_map: Looks up each source's real tier.
        result: Collects the fails and warns.

    Returns:
        The tiers that count for this claim.
    """
    tiers: list[int] = []
    for source in claim.sources:
        looked_up = tier_map.lookup(source.url)
        written = int(source.label[1]) if source.label.startswith("T") else None
        if looked_up.tier is not None:
            if written != looked_up.tier:
                result.fails.append(
                    f"{claim.claim_id}: {source.url} is written {source.label} "
                    f"but the map says {looked_up.label} ({looked_up.matched})."
                )
            tiers.append(looked_up.tier)
            continue
        if looked_up.label == "UNKNOWN":
            result.warns.append(
                f"{claim.claim_id}: {source.url} is not in tiers.yaml; "
                "classify it in Notes and add it to the map."
            )
        if written is None:
            result.fails.append(
                f"{claim.claim_id}: {source.url} is a {looked_up.label} source; "
                "write the tier of the item it holds."
            )
        else:
            tiers.append(written)
    return tiers


def audit_green_light(ledger: Ledger, result: AuditResult) -> None:
    """Check the Green-Light list is real and enough to build an item.

    Args:
        ledger: The parsed ledger.
        result: Collects the fails.
    """
    if not ledger.green_light:
        result.fails.append("The '## Green-Light' section lists no ids.")
    kinds: set[str] = set()
    for claim_id in ledger.green_light:
        claim = ledger.claim(claim_id)
        if claim is None:
            result.fails.append(f"Green-Light lists {claim_id}, which has no block.")
        elif not claim.is_usable:
            result.fails.append(f"Green-Light lists {claim_id}, ruled DO NOT USE.")
        else:
            kinds.add(claim.fields.get("Kind", ""))
    for needed in ("definition", "limitation"):
        if needed not in kinds:
            result.fails.append(
                f"No green-lit '{needed}' claim: not enough to build an item."
            )
