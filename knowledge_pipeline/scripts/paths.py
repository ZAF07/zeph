from pathlib import Path

PIPELINE_DIR = Path(__file__).resolve().parent.parent
REPO_ROOT = PIPELINE_DIR.parent
ITEMS_DIR = PIPELINE_DIR / "items"
TIERS_FILE = PIPELINE_DIR / ".claude" / "skills" / "source-tiering" / "tiers.yaml"
ENV_FILE = REPO_ROOT / ".env"
APPROVED_DIR = REPO_ROOT / "src" / "companion" / "seed" / "approved_knowledge"
FRAMEWORKS_FILE = APPROVED_DIR / "frameworks.json"
APPROVED_ITEMS_DIR = APPROVED_DIR / "items"
GAP_LIST_FILE = PIPELINE_DIR / "gap-list.md"
QUERIES_DIR = PIPELINE_DIR / "queries"

ITEM_FILE_NAME = "item.json"
LEDGER_FILE_NAME = "fact-check.md"


def item_dir(slug: str) -> Path:
    """Find the folder that holds one item's pipeline files.

    Args:
        slug: The item's slug, e.g. "mind-reading".

    Returns:
        `knowledge_pipeline/items/<slug>`.
    """
    return ITEMS_DIR / slug
