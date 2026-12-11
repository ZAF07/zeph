#!/bin/sh
# Replay the owner's chat for one model pair, from the worktree root:
#   sh .scratch/knowledge-led-replies/replay/run_pair.sh haiku sonnet
# Needs the worktree stack started with compose.replay.yml and models_as_prod.sql applied.
set -e
planner=$1
composer=$2
key="$planner-$composer"
dir=.scratch/knowledge-led-replies/replay
psql_in() {
  docker compose exec -T postgres sh -c "psql -U \$POSTGRES_USER -d \$POSTGRES_DB $1"
}
psql_in "-v planner=$planner -v composer=$composer" < "$dir/set_pair.sql"
telegram_id=$(docker compose exec -T -e REPLAY_KEY="$key" backend python - < "$dir/seed_user.py" | tail -1)
echo "Replaying $key as Telegram $telegram_id"
uv run python "$dir/send_chat.py" "$telegram_id"
psql_in "-v key=$key" < "$dir/close_conversation.sql"
