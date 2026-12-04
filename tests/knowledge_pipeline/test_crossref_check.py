from typing import Any

import pytest

from knowledge_pipeline.scripts.crossref import check_doi, titles_match
from knowledge_pipeline.scripts.database import (
    NotLocalDatabaseError,
    local_database_url,
)

ENV = {
    "POSTGRES_USER": "companion",
    "POSTGRES_PASSWORD": "secret",
    "POSTGRES_DB": "companion",
    "POSTGRES_PORT": "5442",
    "COMPOSE_PROFILES": "local,eval",
}


def work(title: str, year: int = 2016, **extra: Any) -> dict[str, Any]:
    return {"title": [title], "published": {"date-parts": [[year]]}, **extra}


def test_a_real_doi_with_the_right_title_passes() -> None:
    check = check_doi(
        "10.1/x", "Catastrophic thinking", 2016, lambda _: work("Catastrophic Thinking")
    )

    assert check.problems == []


def test_an_unknown_doi_fails() -> None:
    check = check_doi("10.1/x", "Anything", 2016, lambda _: None)

    assert check.problems == ["Crossref has no record of this DOI."]


def test_a_doi_pointing_at_another_work_fails() -> None:
    check = check_doi(
        "10.1/x", "Self-compassion and wellbeing", 2016, lambda _: work("Soil nitrogen")
    )

    assert check.problems == ["Title differs from Crossref's: 'Soil nitrogen'."]


def test_a_retraction_notice_fails() -> None:
    check = check_doi("10.1/x", "", None, lambda _: work("RETRACTED: A study"))

    assert check.problems == ["Crossref marks this work as retracted."]


def test_a_year_far_off_is_a_warning() -> None:
    check = check_doi("10.1/x", "A study", 2001, lambda _: work("A study", 2016))

    assert check.problems == []
    assert check.warnings == ["Year 2001 differs from Crossref's 2016."]


def authored(*names: tuple[str, str]) -> dict[str, Any]:
    return work("A study", author=[{"given": g, "family": f} for g, f in names])


def test_a_wrong_first_name_fails() -> None:
    check = check_doi(
        "10.1/x",
        "A study",
        2016,
        lambda _: authored(("David", "Berle"), ("Denise", "Moulds")),
        authors=["Daniel Berle", "Denise Moulds"],
    )

    assert check.problems == [
        "Author 'Daniel Berle' differs from Crossref's 'David Berle'."
    ]


def test_initials_and_accents_match_full_names() -> None:
    check = check_doi(
        "10.1/x",
        "A study",
        2016,
        lambda _: authored(
            ("Sarah-Jane", "Leslie"), ("Riza Gökcer", "Tulaci"), ("P.M", "Salkovskis")
        ),
        authors=["S.-J. Leslie", "Rıza Gökçer Tulaci", "Paul M. Salkovskis"],
    )

    assert check.problems == []


def test_two_authors_with_one_surname_both_match() -> None:
    check = check_doi(
        "10.1/x",
        "A study",
        2016,
        lambda _: authored(("Julieta", "Galante"), ("Ignacio", "Galante")),
        authors=["Julieta Galante", "Ignacio Galante"],
    )

    assert check.problems == []


def test_a_noted_crossref_misspelling_is_only_a_warning() -> None:
    check = check_doi(
        "10.1/x",
        "A study",
        2016,
        lambda _: authored(("PHILIP R.", "SHAVER")),
        authors=["Phillip R. Shaver"],
        author_note="Crossref misspells Phillip Shaver's first name.",
    )

    assert check.problems == []
    assert check.warnings == [
        "Author 'Phillip R. Shaver' differs from Crossref's 'PHILIP R. SHAVER' (noted)."
    ]


def test_titles_match_allows_subtitles_and_case() -> None:
    assert titles_match("Catastrophic thinking", "Catastrophic Thinking: A process")
    assert not titles_match("Catastrophic thinking", "Values in therapy")


def test_the_database_is_the_local_one_from_env() -> None:
    url = local_database_url(ENV, "localhost")

    assert (url.host, url.port, url.database) == ("localhost", 5442, "companion")


def test_a_non_local_host_is_refused() -> None:
    with pytest.raises(NotLocalDatabaseError):
        local_database_url(ENV, "db.example.com")


def test_the_production_env_is_refused() -> None:
    with pytest.raises(NotLocalDatabaseError):
        local_database_url({**ENV, "COMPOSE_PROFILES": "prod"}, "localhost")
