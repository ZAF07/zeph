from pathlib import Path

import pytest
import yaml

from companion.adapters.seed_yaml import read_seed_yaml

SEED_DIR = Path(__file__).parent.parent.parent / "src/companion/seed"
SEED_FILES = sorted(SEED_DIR.rglob("*.yaml"))


def test_there_are_seed_files_to_check() -> None:
    assert len(SEED_FILES) > 10


@pytest.mark.parametrize("seed_file", SEED_FILES, ids=lambda path: path.name)
def test_a_seed_file_reads_the_same_as_the_plain_yaml_reader(seed_file: Path) -> None:
    assert read_seed_yaml(seed_file) == yaml.safe_load(seed_file.read_text())
