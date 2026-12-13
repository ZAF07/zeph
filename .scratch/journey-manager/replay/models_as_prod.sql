-- The reply path's models as prod runs them (read-only check, 13 Dec 2026, ~16:50 SGT, Asia/Singapore).
-- The Journey check is new in this release; it runs on Sonnet, as decided in the grill.
-- docker compose exec -T postgres sh -c 'psql -U $POSTGRES_USER -d $POSTGRES_DB' < models_as_prod.sql
update platform_settings set value = '"anthropic/claude-sonnet-5.5"'
where key in ('journey_check_model', 'understand_stage_planner_model', 'response_model',
              'casual_planner_model', 'memory_processing_model');
update platform_settings set value = '"anthropic/claude-haiku-5.5"'
where key in ('understanding_model', 'conversation_director_model', 'step_check_model',
              'journey_judging_model', 'formulation_model', 'life_thread_keeping_model',
              'observation_model', 'curiosity_keeping_model', 'journey_follow_up_model',
              'reflect_stage_planner_model', 'act_stage_planner_model', 'check_in_model',
              'portrait_model');
update platform_settings set value = '"deepseek/deepseek-v4.1-flash-1017"'
where key in ('knowledge_fit_check_model', 'safeguard_model', 'move_outcome_keeping_model',
              'life_map_model', 'pattern_model', 'gap_match_model', 'formulation_at_once_model',
              'personal_sticker_keeping_model', 'photo_model');
update platform_settings set value = 'true'
where key in ('journey_check_thinking', 'understanding_thinking', 'conversation_director_thinking',
              'journey_judging_thinking', 'casual_planner_thinking',
              'understand_stage_planner_thinking', 'response_thinking', 'safeguard_thinking');
update platform_settings set value = 'false'
where key in ('knowledge_fit_check_thinking', 'gap_match_thinking');
select key, value from platform_settings
where right(key, 6) = '_model' or right(key, 9) = '_thinking'
order by key;
