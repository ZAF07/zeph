from uuid import uuid4

from sqlalchemy import Engine, text

from companion.adapters.postgres.database import migrate
from tests.fakes import FakeEmbedder
from tests.knowledge_base_helpers import publish_breath_entry
from tests.test_formulations_migration import add_user_with_a_pattern
from tests.test_understanding_migrations import downgrade_to

BEFORE = "0166"
CUT_OFF = (
    "One way to see it: at home she may be quietly filling in what they think.",
    "one way to see it: at home she",
    "at home she may be quietly filling in",
)
NAMED_BY_THE_MODEL = (
    "One way to see it: time with dogs may feel full, as the welcome is clear.",
    "finding welcome in dogs' greetings",
    "finding welcome in dogs' greetings",
)
NO_FRAMING = (
    "They may say yes to everyone because displeasure feels worse.",
    "say yes to everyone",
    "say yes to everyone",
)


def add_named_formulation(
    engine: Engine,
    user_id: str,
    pattern_id: str,
    version_id: str,
    hypothesis: str,
    plain_name: str,
) -> str:
    """Store a Formulation with a hypothesis and a plain name."""
    formulation_id = str(uuid4())
    with engine.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO formulations (id, user_id, pattern_id, "
                "knowledge_version_id, hypothesis, reasoning, status, plain_name, "
                "created_at, updated_at) VALUES (:id, :user_id, :pattern_id, "
                ":version_id, :hypothesis, 'Their words.', 'hypothesised', "
                ":plain_name, now(), now())"
            ),
            {
                "id": formulation_id,
                "user_id": user_id,
                "pattern_id": pattern_id,
                "version_id": version_id,
                "hypothesis": hypothesis,
                "plain_name": plain_name,
            },
        )
    return formulation_id


def stored_plain_name(engine: Engine, formulation_id: str) -> str:
    """A Formulation's stored plain name."""
    with engine.connect() as connection:
        name: str = connection.execute(
            text("SELECT plain_name FROM formulations WHERE id = :id"),
            {"id": formulation_id},
        ).scalar_one()
    return name


def test_only_cut_off_plain_names_are_renamed(
    engine: Engine, database_url: str
) -> None:
    version_id = publish_breath_entry(engine, FakeEmbedder())
    downgrade_to(database_url, BEFORE)
    try:
        user_id, pattern_id = add_user_with_a_pattern(engine)
        ids = {
            case: add_named_formulation(
                engine, user_id, pattern_id, version_id, case[0], case[1]
            )
            for case in (CUT_OFF, NAMED_BY_THE_MODEL, NO_FRAMING)
        }
    finally:
        migrate(database_url)

    for (_, _, name_after), formulation_id in ids.items():
        assert stored_plain_name(engine, formulation_id) == name_after
