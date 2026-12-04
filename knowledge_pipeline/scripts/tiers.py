import re
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import unquote, urlparse

import yaml

CONTAINER = "CONTAINER"
UNKNOWN = "UNKNOWN"
DOI_IN_URL = re.compile(r"(10\.\d{4,9}/\S+)", re.IGNORECASE)


@dataclass(frozen=True)
class TierLookup:
    """The tier the map gives a source.

    Attributes:
        tier: 1 (strongest) to 6 (leads only), or None for a container or
            an unknown source.
        label: "T1" to "T6", "CONTAINER" or "UNKNOWN".
        matched: The domain or DOI prefix that decided it, or "" if none.
    """

    tier: int | None
    label: str
    matched: str


class TierMap:
    """Looks up a source's tier from `tiers.yaml`, so no model judges it.

    Domains match on the host and its parents (`www.ncbi.nlm.nih.gov` matches
    `nih.gov`). A DOI, in a doi.org link or as a bare DOI, is tiered by its
    publisher prefix (e.g. `10.1037` is the APA).
    """

    def __init__(self, domains: dict[str, int | str], doi_prefixes: dict[str, int]):
        """Keep the map.

        Args:
            domains: Domain to tier (1-6) or "CONTAINER".
            doi_prefixes: DOI prefix to tier (1-6).
        """
        self._domains = {domain.lower(): tier for domain, tier in domains.items()}
        self._doi_prefixes = doi_prefixes

    @classmethod
    def from_file(cls, tiers_file: Path) -> "TierMap":
        """Read the map from a YAML file with `domains` and `doi_prefixes`.

        Args:
            tiers_file: Path to `tiers.yaml`.

        Returns:
            The map.
        """
        data = yaml.safe_load(tiers_file.read_text(encoding="utf-8"))
        domains: dict[str, int | str] = {}
        for tier_name, tier_domains in data["domains"].items():
            for domain in tier_domains:
                domains[domain] = (
                    tier_name if tier_name == CONTAINER else int(tier_name)
                )
        doi_prefixes = {
            str(prefix): int(tier_name)
            for tier_name, prefixes in data["doi_prefixes"].items()
            for prefix in prefixes
        }
        return cls(domains, doi_prefixes)

    def lookup(self, source: str) -> TierLookup:
        """Tier a source given as a URL or a bare DOI.

        Args:
            source: A URL (`https://doi.org/10.1037/...`) or a DOI.

        Returns:
            The tier, with what matched.
        """
        doi = doi_from(source)
        if doi is not None:
            prefix = doi.split("/", 1)[0]
            if prefix in self._doi_prefixes:
                tier = self._doi_prefixes[prefix]
                return TierLookup(tier, f"T{tier}", prefix)
        host = urlparse(source if "//" in source else f"//{source}").hostname or ""
        parts = host.lower().split(".")
        for start in range(len(parts) - 1):
            domain = ".".join(parts[start:])
            if domain in self._domains:
                found = self._domains[domain]
                if found == CONTAINER:
                    return TierLookup(None, CONTAINER, domain)
                return TierLookup(int(found), f"T{found}", domain)
        return TierLookup(None, UNKNOWN, "")


def doi_from(source: str) -> str | None:
    """Pull a DOI out of a URL or a bare DOI.

    Args:
        source: A URL or a DOI.

    Returns:
        The DOI in lower case, without trailing punctuation, or None.
    """
    match = DOI_IN_URL.search(unquote(source))
    if match is None:
        return None
    return match.group(1).rstrip(".,;)").lower()
