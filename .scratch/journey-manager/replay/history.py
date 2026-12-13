"""Print the owner's texts and prod's replies before a turn, as REPLAY_HISTORY.

    uv run python .scratch/journey-manager/replay/history.py 4

prints turns 1 to 3 of the first chat as JSON [[direction, text], ...], for
seed_user.py, so a replay can start at turn 4 with the chat so far.
"""

import json
import sys
from pathlib import Path

CHATS = json.loads((Path(__file__).parent / "owner_chats.json").read_text())


def main() -> None:
    """Print the messages before the turn given."""
    first = int(sys.argv[1])
    history = []
    for turn in CHATS[0][: first - 1]:
        history += [["incoming", words] for _, words in turn["texts"]]
        history += [["outgoing", words] for words in turn["prod"]]
    print(json.dumps(history, ensure_ascii=False))


main()
