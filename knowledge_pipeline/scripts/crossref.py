import json
import re
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

CROSSREF_WORKS = "https://api.crossref.org/works/"
USER_AGENT = "knowledge-pipeline/1.0 (DOI check)"
WORD = re.compile(r"[a-z0-9]+")
TITLE_OVERLAP_NEEDED = 0.6

FetchWork = Callable[[str], dict[str, Any] | None]


@dataclass(frozen=True)
class DoiCheck:
    """What Crossref says about one DOI.

    Attributes:
        doi: The DOI checked.
        problems: Why it can't be cited as given; empty when it can.
        warnings: Things to look at that don't block it.
        crossref_title: The title Crossref holds, or "" if not found.
    """

    doi: str
    problems: list[str]
    warnings: list[str]
    crossref_title: str


def fetch_crossref_work(doi: str) -> dict[str, Any] | None:
    """Fetch a DOI's record from the Crossref API.

    Args:
        doi: A bare DOI.

    Returns:
        The record's `message`, or None if Crossref doesn't know the DOI.

    Raises:
        urllib.error.URLError: When Crossref can't be reached.
    """
    request = urllib.request.Request(
        CROSSREF_WORKS + urllib.parse.quote(doi, safe="/"),
        headers={"User-Agent": USER_AGENT},
    )
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            message: dict[str, Any] = json.load(response)["message"]
            return message
    except urllib.error.HTTPError as error:
        if error.code == 404:
            return None
        raise


def check_doi(
    doi: str,
    title: str,
    year: int | None,
    fetch_work: FetchWork,
    authors: list[str] | None = None,
    author_note: str = "",
) -> DoiCheck:
    """Check a cited DOI is real, is the work named, and is not retracted.

    Args:
        doi: The DOI cited.
        title: The title the pipeline gives the source, or "" to skip the
            title check.
        year: The year the pipeline gives it, or None.
        fetch_work: Fetches the Crossref record (None when not found).
        authors: The author names the pipeline gives, or None to skip the
            author check.
        author_note: Why a name differs from Crossref on purpose (Crossref
            itself is wrong); when given, a differing name is only a warning.

    Returns:
        The check, with problems that block citing it.
    """
    work = fetch_work(doi)
    if work is None:
        return DoiCheck(doi, ["Crossref has no record of this DOI."], [], "")
    crossref_title = " ".join(work.get("title") or [""]).strip()
    problems: list[str] = []
    warnings: list[str] = []
    if is_retracted(work):
        problems.append("Crossref marks this work as retracted.")
    if title and not titles_match(title, crossref_title):
        problems.append(f"Title differs from Crossref's: '{crossref_title}'.")
    crossref_year = published_year(work)
    if year is not None and crossref_year is not None and abs(year - crossref_year) > 1:
        warnings.append(f"Year {year} differs from Crossref's {crossref_year}.")
    for difference in author_differences(authors or [], work.get("author") or []):
        if author_note:
            warnings.append(f"{difference[:-1]} (noted).")
        else:
            problems.append(difference)
    return DoiCheck(doi, problems, warnings, crossref_title)


def name_parts(name: str) -> list[str]:
    """Split a name into plain lower-case parts, without accents or dots.

    Args:
        name: A name or part of one, e.g. "S.-J." or "Rıza Gökçer".

    Returns:
        Its parts, e.g. ["s", "j"] or ["riza", "gokcer"].
    """
    flat = unicodedata.normalize("NFKD", name.replace("ı", "i"))
    letters = "".join(c for c in flat if not unicodedata.combining(c)).lower()
    return WORD.findall(letters)


def same_first_name(ours: list[str], theirs: list[str]) -> bool:
    """Whether two given names agree, allowing an initial for a full name.

    Args:
        ours: The pipeline's given-name parts.
        theirs: Crossref's given-name parts.

    Returns:
        True if the first parts are equal, or one is an initial and the
        first letters are equal.
    """
    if not ours or not theirs:
        return True
    if len(ours[0]) == 1 or len(theirs[0]) == 1:
        return ours[0][0] == theirs[0][0]
    return ours[0] == theirs[0]


def author_differences(
    authors: list[str], crossref_authors: list[dict[str, Any]]
) -> list[str]:
    """List the pipeline's authors whose first name differs from Crossref's.

    An author is compared with every Crossref author of the same surname, so
    two authors sharing a surname both match. Authors Crossref doesn't list
    by that surname, and single-word names, are not checked.

    Args:
        authors: The pipeline's names, given name first.
        crossref_authors: Crossref's `author` list, each with `given` and
            `family`.

    Returns:
        One message per differing author.
    """
    differences = []
    for author in authors:
        parts = name_parts(author)
        if len(parts) < 2:
            continue
        namesakes = [
            person
            for person in crossref_authors
            if person.get("given")
            and name_parts(person.get("family", ""))[-1:] == parts[-1:]
        ]
        if not namesakes:
            continue
        given = name_parts(author.rsplit(" ", 1)[0])
        if not any(same_first_name(given, name_parts(p["given"])) for p in namesakes):
            crossref_name = f"{namesakes[0]['given']} {namesakes[0]['family']}"
            differences.append(
                f"Author '{author}' differs from Crossref's '{crossref_name}'."
            )
    return differences


def is_retracted(work: dict[str, Any]) -> bool:
    """Whether a Crossref record is retracted or is itself a retraction notice.

    Args:
        work: The Crossref record.

    Returns:
        True if an update of type retraction points at it, or its title says
        it is retracted.
    """
    updates = work.get("updated-by") or []
    if any(update.get("type") == "retraction" for update in updates):
        return True
    title = " ".join(work.get("title") or []).lower()
    return title.startswith(("retracted", "retraction"))


def titles_match(ours: str, theirs: str) -> bool:
    """Whether two titles name the same work, allowing subtitles and case.

    Args:
        ours: The pipeline's title.
        theirs: Crossref's title.

    Returns:
        True if one holds the other, or most of the shorter one's words
        appear in the longer one.
    """
    our_words = WORD.findall(ours.lower())
    their_words = WORD.findall(theirs.lower())
    if not our_words or not their_words:
        return False
    if " ".join(our_words) in " ".join(their_words) or " ".join(
        their_words
    ) in " ".join(our_words):
        return True
    shorter, longer = sorted((our_words, their_words), key=len)
    shared = sum(1 for word in shorter if word in set(longer))
    return shared / len(shorter) >= TITLE_OVERLAP_NEEDED


def published_year(work: dict[str, Any]) -> int | None:
    """Read the year a Crossref record was published.

    Args:
        work: The Crossref record.

    Returns:
        The year, or None if it has none.
    """
    for key in ("published", "published-print", "published-online", "issued"):
        parts = (work.get(key) or {}).get("date-parts") or [[]]
        if parts and parts[0] and parts[0][0]:
            return int(parts[0][0])
    return None
