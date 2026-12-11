-- Set the Understand Stage Planner and Response Composer models for one pair.
-- docker compose exec -T postgres sh -c 'psql -U $POSTGRES_USER -d $POSTGRES_DB -v planner=haiku -v composer=sonnet' < set_pair.sql
update platform_settings set value = to_jsonb('anthropic/claude-' || :'planner' || '-5.5')
where key = 'understand_stage_planner_model';
update platform_settings set value = to_jsonb('anthropic/claude-' || :'composer' || '-5.5')
where key = 'response_model';
select key, value from platform_settings
where key in ('understand_stage_planner_model', 'response_model');
