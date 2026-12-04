import copy
import json
from pathlib import Path
from typing import Any

from knowledge_pipeline.scripts.paths import PIPELINE_DIR, TIERS_FILE
from knowledge_pipeline.scripts.tiers import TierMap

TEMPLATES = PIPELINE_DIR / "templates"
EXAMPLE_ITEM: dict[str, Any] = json.loads(
    (TEMPLATES / "item.example.json").read_text("utf-8")
)
EXAMPLE_LEDGER = (TEMPLATES / "fact-check.example.md").read_text("utf-8")
TIER_MAP = TierMap.from_file(TIERS_FILE)


def example_item() -> dict[str, Any]:
    """A fresh copy of the template item, safe to change."""
    return copy.deepcopy(EXAMPLE_ITEM)


def write_item_folder(
    parent: Path, item: dict[str, Any], ledger: str = EXAMPLE_LEDGER
) -> Path:
    """Write an item and its ledger into a folder named after its slug."""
    folder = parent / item["item"]["slug"]
    folder.mkdir()
    (folder / "item.json").write_text(json.dumps(item), "utf-8")
    (folder / "fact-check.md").write_text(ledger, "utf-8")
    return folder
