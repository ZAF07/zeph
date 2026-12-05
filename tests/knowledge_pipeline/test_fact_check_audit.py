from knowledge_pipeline.scripts.ledger import audit_ledger, parse_ledger
from tests.knowledge_pipeline.helpers import EXAMPLE_LEDGER, TIER_MAP


def audit(text: str) -> list[str]:
    return audit_ledger(parse_ledger(text), TIER_MAP).fails


def test_the_example_ledger_passes_the_gate() -> None:
    result = audit_ledger(parse_ledger(EXAMPLE_LEDGER), TIER_MAP)

    assert result.fails == []


def test_the_ledger_is_parsed_into_claims_and_the_green_light() -> None:
    ledger = parse_ledger(EXAMPLE_LEDGER)

    assert [claim.claim_id for claim in ledger.claims] == [
        "FC-001",
        "FC-002",
        "FC-003",
        "FC-004",
    ]
    assert ledger.green_light == ["FC-001", "FC-003", "FC-004"]
    first = ledger.claims[0]
    assert first.fields["Kind"] == "definition"
    assert [source.label for source in first.sources] == ["T1", "T1"]


def test_a_usable_claim_without_sources_fails() -> None:
    text = EXAMPLE_LEDGER.replace(
        "  - T1 | https://doi.org/10.1037/1040-3590.7.4.524 | scale measuring "
        "magnification, rumination, helplessness\n",
        "",
    ).replace(
        "  - T1 | https://doi.org/10.1007/s10608-016-9763-3 | review defining "
        "catastrophic thinking across conditions\n",
        "",
    )

    assert "FC-001: no sources." in audit(text)


def test_a_usable_claim_on_tier_5_or_6_sources_only_fails() -> None:
    text = EXAMPLE_LEDGER.replace(
        "  - T1 | https://doi.org/10.1007/s10608-016-9763-3 | names the need",
        "  - T5 | https://en.wikipedia.org/wiki/Catastrophizing | names the need",
    )

    assert "FC-003: a usable claim needs a T1 or T2 source." in audit(text)


def test_a_tier_written_differently_from_the_map_fails() -> None:
    text = EXAMPLE_LEDGER.replace(
        "  - T6 | https://www.reddit.com/r/psychology/",
        "  - T1 | https://www.reddit.com/r/psychology/",
    )

    assert any("written T1 but the map says T6" in fail for fail in audit(text))


def test_solid_without_independent_corroboration_fails() -> None:
    text = EXAMPLE_LEDGER.replace(
        "- Corroboration: independent", "- Corroboration: same-origin"
    )

    assert any("'Solid' needs 2+ sources" in fail for fail in audit(text))


def test_a_verdict_must_match_its_epistemic_status() -> None:
    text = EXAMPLE_LEDGER.replace(
        "- Verdict: Supported\n- Epistemic status: supported",
        "- Verdict: Supported\n- Epistemic status: well_established",
    )

    assert any("verdict 'Supported' allows" in fail for fail in audit(text))


def test_green_lighting_a_do_not_use_claim_fails() -> None:
    text = EXAMPLE_LEDGER.replace(
        "- use: FC-001, FC-003, FC-004", "- use: FC-001, FC-002, FC-003"
    )

    assert "Green-Light lists FC-002, ruled DO NOT USE." in audit(text)


def test_a_ledger_without_a_green_lit_limitation_fails() -> None:
    text = EXAMPLE_LEDGER.replace("- use: FC-001, FC-003, FC-004", "- use: FC-001")

    assert "No green-lit 'limitation' claim: not enough to build an item." in audit(
        text
    )


def test_an_unknown_source_is_a_warning_not_a_fail() -> None:
    text = EXAMPLE_LEDGER.replace(
        "  - T6 | https://www.reddit.com/r/psychology/",
        "  - T4 | https://example-therapy-centre.org/catastrophising",
    )

    result = audit_ledger(parse_ledger(text), TIER_MAP)

    assert result.fails == []
    assert any("not in tiers.yaml" in warn for warn in result.warns)


def test_a_finding_needs_a_study() -> None:
    text = EXAMPLE_LEDGER.replace(
        "- Kind: limitation\n- Verdict: Supported",
        "- Kind: finding\n- Verdict: Supported",
    ).replace(
        "  - T1 | https://doi.org/10.1007/s10608-016-9763-3 | names the need",
        "  - T2 | https://plato.stanford.edu/entries/x/ | names the need",
    )

    assert "FC-003: a finding needs a T1 source (a study)." in audit(text)


def test_doi_links_are_tiered_by_publisher_prefix() -> None:
    assert TIER_MAP.lookup("https://doi.org/10.1037/1040-3590.7.4.524").label == "T1"
    assert TIER_MAP.lookup("https://doi.org/10.4324/9780203").label == "T2"
    assert TIER_MAP.lookup("https://doi.org/10.9999/unknown").label == "CONTAINER"
    assert TIER_MAP.lookup("https://www.psychologytoday.com/blog/x").label == "T6"
