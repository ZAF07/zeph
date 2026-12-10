"""Read the JSON object in a model's answer.

Models sometimes write a line of prose before their JSON or wrap it in
```json marks. Cutting from the first "{" to the last "}" reads both.
"""

import json
from typing import Any


def read_json_object(answer: str) -> dict[str, Any] | None:
    """Read the JSON object in a model's answer, ignoring anything around it.

    Args:
        answer: The model's answer.

    Returns:
        The object from the first "{" to the last "}"; None when there is
        none or it isn't valid JSON.
    """
    start, end = answer.find("{"), answer.rfind("}")
    if start == -1 or end < start:
        return None
    try:
        parsed: Any = json.loads(answer[start : end + 1])
    except ValueError:
        return None
    return parsed if isinstance(parsed, dict) else None
