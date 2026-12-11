-- The reply path's models as prod runs them (read-only check, 11 Dec 2026, ~22:30 SGT, Asia/Singapore).
-- The two models each pair changes are set by set_pair.sql.
update platform_settings set value = '"anthropic/claude-haiku-5.5"'
where key in ('understanding_model', 'conversation_director_model', 'step_check_model',
              'journey_judging_model', 'formulation_model', 'life_thread_keeping_model',
              'observation_model', 'curiosity_keeping_model', 'journey_follow_up_model');
update platform_settings set value = '"anthropic/claude-sonnet-5.5"'
where key in ('casual_planner_model', 'memory_processing_model');
update platform_settings set value = '"deepseek/deepseek-v4.1-flash-1017"'
where key in ('knowledge_fit_check_model', 'safeguard_model', 'move_outcome_keeping_model',
              'life_map_model', 'pattern_model', 'gap_match_model', 'formulation_at_once_model');
update platform_settings set value = 'true'
where key in ('understanding_thinking', 'conversation_director_thinking', 'step_check_thinking',
              'journey_judging_thinking', 'casual_planner_thinking', 'understand_stage_planner_thinking',
              'response_thinking', 'safeguard_thinking');
update platform_settings set value = 'false'
where key in ('knowledge_fit_check_thinking', 'gap_match_thinking');
select key, value from platform_settings
where key like '%\_model' escape '\' or key like '%\_thinking' escape '\'
order by key;
