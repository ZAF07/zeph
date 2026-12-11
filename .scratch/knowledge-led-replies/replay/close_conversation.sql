-- Close a replay User's Conversations without running the Conversation-end steps (they cost money, and the replay doesn't need them).
-- docker compose exec -T postgres sh -c 'psql -U $POSTGRES_USER -d $POSTGRES_DB -v key=haiku-sonnet' < close_conversation.sql
update conversations
set ended_at = coalesce(ended_at, now()), processed_at = coalesce(processed_at, now())
where user_id = (select id from users where auth_id = 'load-test-replay-' || :'key');
