import argparse
import sys

from knowledge_pipeline.scripts.crossref import check_doi, fetch_crossref_work
from knowledge_pipeline.scripts.ledger import audit_ledger, parse_ledger
from knowledge_pipeline.scripts.paths import LEDGER_FILE_NAME, TIERS_FILE, item_dir
from knowledge_pipeline.scripts.tiers import TierMap, doi_from


def main(arguments: list[str]) -> int:
    """Tier sources, audit a fact-check ledger, or check its DOIs.

    `tier <url> ...` prints each source's tier. `tier --audit <slug>` runs the
    hard gate on `items/<slug>/fact-check.md` and exits 1 on any FAIL.
    `tier --dois <slug>` checks every DOI the ledger cites with Crossref.

    Args:
        arguments: The command-line arguments.

    Returns:
        The exit code: 0 when everything passes.
    """
    parser = argparse.ArgumentParser(prog="kp tier")
    parser.add_argument("sources", nargs="*", help="URLs or DOIs to tier")
    parser.add_argument("--audit", metavar="SLUG", help="audit an item's ledger")
    parser.add_argument("--dois", metavar="SLUG", help="check a ledger's DOIs")
    parsed = parser.parse_args(arguments)
    tier_map = TierMap.from_file(TIERS_FILE)
    if parsed.audit:
        return audit(parsed.audit, tier_map)
    if parsed.dois:
        return check_ledger_dois(parsed.dois)
    for source in parsed.sources:
        found = tier_map.lookup(source)
        print(f"{found.label:<9} {source}  ({found.matched or 'no match'})")
    return 0


def audit(slug: str, tier_map: TierMap) -> int:
    """Run the fact-check gate on one item's ledger and print the result.

    Args:
        slug: The item's slug.
        tier_map: The tier map.

    Returns:
        0 if the gate passes, else 1.
    """
    ledger = parse_ledger((item_dir(slug) / LEDGER_FILE_NAME).read_text("utf-8"))
    result = audit_ledger(ledger, tier_map)
    for fail in result.fails:
        print(f"FAIL  {fail}")
    for warn in result.warns:
        print(f"WARN  {warn}")
    usable = sum(1 for claim in ledger.claims if claim.is_usable)
    print(
        f"{len(ledger.claims)} claims, {usable} usable, "
        f"{len(ledger.green_light)} green-lit: "
        f"{'PASS' if result.passed else 'FAIL'}"
    )
    return 0 if result.passed else 1


def check_ledger_dois(slug: str) -> int:
    """Check every DOI cited in a ledger exists and is not retracted.

    Prints Crossref's title for each, so the fact-checker can confirm it is
    the work it meant.

    Args:
        slug: The item's slug.

    Returns:
        0 if every DOI passes, else 1.
    """
    ledger = parse_ledger((item_dir(slug) / LEDGER_FILE_NAME).read_text("utf-8"))
    dois = sorted(
        {
            doi
            for claim in ledger.claims
            for source in claim.sources
            if (doi := doi_from(source.url)) is not None
        }
    )
    failed = False
    for doi in dois:
        result = check_doi(doi, "", None, fetch_crossref_work)
        status = "FAIL" if result.problems else "OK  "
        failed = failed or bool(result.problems)
        print(f"{status}  {doi}  {result.crossref_title or ''}")
        for problem in result.problems:
            print(f"      {problem}")
    print(f"{len(dois)} DOIs checked: {'FAIL' if failed else 'PASS'}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
