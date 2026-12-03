from pathlib import Path
from typing import Any

import yaml


def read_seed_yaml(seed_file: Path) -> Any:
    """Read a seed YAML file with PyYAML's fast C reader.

    It gives the same result as `yaml.safe_load` but is many times faster,
    which matters because every test seeds a fresh database.

    Args:
        seed_file: The YAML file to read.

    Returns:
        What the file holds, as plain Python values.
    """
    return yaml.load(seed_file.read_text(), Loader=yaml.CSafeLoader)
