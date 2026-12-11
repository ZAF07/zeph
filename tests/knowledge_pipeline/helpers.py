import copy
import json
import subprocess
from pathlib import Path
from typing import Any
from uuid import uuid4

from sqlalchemy import Engine, text

from knowledge_pipeline.scripts.paths import PIPELINE_DIR, TIERS_FILE
from knowledge_pipeline.scripts.tiers import TierMap
from tests.fakes import FakeEmbedder
from tests.knowledge_base_helpers import publish_breath_entry

TEMPLATES = PIPELINE_DIR / "templates"
EXAMPLE_ITEM: dict[str, Any] = json.loads(
    (TEMPLATES / "item.example.json").read_text("utf-8")
)
TYPE_FIELDS: dict[str, Any] = json.loads(
    (TEMPLATES / "type-fields.example.json").read_text("utf-8")
)
EXAMPLE_LEDGER = (TEMPLATES / "fact-check.example.md").read_text("utf-8")
TIER_MAP = TierMap.from_file(TIERS_FILE)


def example_item() -> dict[str, Any]:
    """A fresh copy of the template item, safe to change."""
    return copy.deepcopy(EXAMPLE_ITEM)


def typed_item(item_type: str, slug: str, name: str) -> dict[str, Any]:
    """The template item turned into a concept or practice, safe to change.

    It keeps the template's claims, drops the mechanism's `origins` and
    takes the type's fields and links from `type-fields.example.json`.
    """
    item = example_item()
    block = copy.deepcopy(TYPE_FIELDS[item_type])
    item["item"] = {"slug": slug, "name": name, "type": item_type}
    del item["version"]["origins"]
    item["version"].update(block["version"])
    item["links"] = block["links"]
    return item


def concept_item() -> dict[str, Any]:
    """A concept that pairs with the template's mechanism."""
    return typed_item("concept", "dichotomy-of-control-example", "Dichotomy of control")


def practice_item() -> dict[str, Any]:
    """A practice that targets the template's mechanism."""
    return typed_item("practice", "body-scan-example", "Body scan")


EXAMPLE_TYPES = {"catastrophising-example": "mechanism"}


def write_item_folder(
    parent: Path, item: dict[str, Any], ledger: str = EXAMPLE_LEDGER
) -> Path:
    """Write an item and its ledger into a folder named after its slug."""
    folder = parent / item["item"]["slug"]
    folder.mkdir()
    (folder / "item.json").write_text(json.dumps(item), "utf-8")
    (folder / "fact-check.md").write_text(ledger, "utf-8")
    return folder


def add_user(engine: Engine) -> str:
    """Add a User, written straight into the table."""
    user_id = str(uuid4())
    with engine.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO users (id, auth_id, role, created_at) "
                "VALUES (:id, :auth_id, 'user', now())"
            ),
            {"id": user_id, "auth_id": f"auth_{user_id}"},
        )
    return user_id


EMBEDDING = "[" + ",".join(["0.1"] * 384) + "]"


def add_pattern(
    engine: Engine,
    user_id: str,
    name: str,
    status: str,
    checked: bool,
    from_lead: bool = False,
) -> str:
    """Add a Pattern, checked by the Formulation step or not."""
    pattern_id = str(uuid4())
    with engine.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO patterns (id, user_id, name, description, situation, "
                "response, status, embedding, first_observed_at, last_observed_at, "
                "created_at, updated_at, formulation_checked_at) VALUES (:id, "
                ":user_id, :name, :description, 'A private situation', "
                "'A private response', :status, CAST(:embedding AS vector), now(), "
                "now(), now(), now(), :checked_at)"
            ),
            {
                "id": pattern_id,
                "user_id": user_id,
                "name": name,
                "description": f"{name}, described.",
                "status": status,
                "embedding": EMBEDDING,
                "checked_at": "2026-12-01" if checked else None,
            },
        )
        if from_lead:
            connection.execute(
                text("UPDATE patterns SET from_lead = true WHERE id = :id"),
                {"id": pattern_id},
            )
    return pattern_id


def add_formulation(engine: Engine, user_id: str, pattern_id: str) -> str:
    """Give a Pattern a Formulation that rests on a published item."""
    formulation_id = str(uuid4())
    version_id = publish_breath_entry(engine, FakeEmbedder())
    with engine.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO formulations (id, user_id, pattern_id, "
                "knowledge_version_id, hypothesis, reasoning, status, created_at, "
                "updated_at) VALUES (:id, :user_id, :pattern_id, :version_id, "
                "'A why', 'Because', 'hypothesised', now(), now())"
            ),
            {
                "id": formulation_id,
                "user_id": user_id,
                "pattern_id": pattern_id,
                "version_id": str(version_id),
            },
        )
    return formulation_id


class RecordingRun:
    """Stands in for `subprocess.run`, keeping each call and giving set output."""

    def __init__(self, stdout: str = "", returncode: int = 0) -> None:
        self.calls: list[dict[str, Any]] = []
        self.stdout = stdout
        self.returncode = returncode

    def __call__(
        self, command: list[str], **options: Any
    ) -> subprocess.CompletedProcess[str]:
        self.calls.append({"command": command, **options})
        return subprocess.CompletedProcess(
            command, self.returncode, stdout=self.stdout, stderr="boom"
        )
