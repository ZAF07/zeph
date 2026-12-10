import copy
import json
from pathlib import Path
from typing import Any
from uuid import uuid4

from sqlalchemy import Engine, text

from knowledge_pipeline.scripts.paths import PIPELINE_DIR, TIERS_FILE
from knowledge_pipeline.scripts.tiers import TierMap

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
