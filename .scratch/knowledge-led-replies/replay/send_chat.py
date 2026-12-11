"""Send the owner's 11 Dec 2026 13:05–13:16 SGT texts to a replay User, in order.

Texts in one burst keep their real gaps (seconds apart, as the owner sent
them); the next burst waits until Zeph's replies stop. Run from the
worktree root after seed_user.py:

    uv run python .scratch/knowledge-led-replies/replay/send_chat.py 9400070194

Reads BACKEND_PORT and TELEGRAM_WEBHOOK_SECRET from the worktree's .env.
"""

import json
import subprocess
import sys
import time
import urllib.request
from pathlib import Path
from typing import Any

BURSTS: list[list[list[Any]]] = json.loads(
    (Path(__file__).parent / "owner_texts.json").read_text()
)
QUIET_SECONDS = 45
MOST_SECONDS_PER_BURST = 300


def read_env() -> dict[str, str]:
    """Read the worktree's .env into a dict."""
    values = {}
    for line in Path(".env").read_text().splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            name, value = line.split("=", 1)
            values[name.strip()] = value.strip()
    return values


def outgoing_count(telegram_id: int) -> int:
    """Count Zeph's messages to the replay User so far."""
    sql = (
        "select count(*) from conversation_messages message "
        "join conversations conversation "
        "on conversation.id = message.conversation_id "
        "join telegram_connections connection "
        "on connection.user_id = conversation.user_id "
        f"where connection.telegram_chat_id = {telegram_id} "
        "and message.direction = 'outgoing'"
    )
    result = subprocess.run(
        [
            "docker",
            "compose",
            "exec",
            "-T",
            "postgres",
            "sh",
            "-c",
            "psql -U $POSTGRES_USER -d $POSTGRES_DB -At",
        ],
        input=sql,
        capture_output=True,
        text=True,
        check=True,
    )
    return int(result.stdout.strip())


def send(env: dict[str, str], telegram_id: int, update_id: int, words: str) -> None:
    """Post one text to the webhook as the replay User."""
    update = {
        "update_id": update_id,
        "message": {
            "message_id": update_id,
            "date": int(time.time()),
            "chat": {"id": telegram_id, "type": "private"},
            "from": {"id": telegram_id, "is_bot": False, "first_name": "Sam"},
            "text": words,
        },
    }
    request = urllib.request.Request(
        f"http://localhost:{env['BACKEND_PORT']}/telegram/webhook",
        data=json.dumps(update).encode(),
        headers={
            "Content-Type": "application/json",
            "X-Telegram-Bot-Api-Secret-Token": env["TELEGRAM_WEBHOOK_SECRET"],
        },
    )
    urllib.request.urlopen(request, timeout=30).read()


def wait_for_replies(telegram_id: int, before: int) -> None:
    """Wait until Zeph has replied and then gone quiet for QUIET_SECONDS."""
    started = time.time()
    last_count, last_change = before, time.time()
    while time.time() - started < MOST_SECONDS_PER_BURST:
        time.sleep(3)
        count = outgoing_count(telegram_id)
        if count != last_count:
            last_count, last_change = count, time.time()
        if count > before and time.time() - last_change >= QUIET_SECONDS:
            return
    print("  (gave up waiting)", flush=True)


def main() -> None:
    """Send every burst, waiting for Zeph after each."""
    telegram_id = int(sys.argv[1])
    env = read_env()
    update_id = telegram_id % 1_000_000 * 100
    for burst in BURSTS:
        before = outgoing_count(telegram_id)
        for gap, words in burst:
            time.sleep(gap)
            update_id += 1
            send(env, telegram_id, update_id, words)
            print(f"> {words}", flush=True)
        wait_for_replies(telegram_id, before)
        print(f"  Zeph has sent {outgoing_count(telegram_id)} so far", flush=True)


main()
