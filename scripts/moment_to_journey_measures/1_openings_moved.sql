-- Openings where Zeph moved the Journey or its aim, per User per week (weeks start Monday, in the User's time zone)
-- Good: moved close to every Opening (zaf moved 0 of 13 on 11 Dec 2026). A Casual reply at an Opening moves when it asks toward its aim; a Stage reply moves when it has a lead Move and no "not now".
with turns as (
  select plan.user_id,
         plan.made_at,
         (plan.form ->> 'opening' = 'taken')::int as moved,
         (plan.form ->> 'opening' in (
           'taken', 'overwhelmed', 'asked_to_stop', 'urgent_new_topic',
           'held_back_without_valid_reason'
         ))::int as opening
  from casual_plans plan
  union all
  select stage.user_id,
         stage.made_at,
         (stage.form ->> 'lead_move' is not null
           and stage.form ->> 'not_now_reason' is null)::int,
         1
  from stage_plans stage
)
select person.name,
       coalesce(person.time_zone, 'UTC') as time_zone,
       date_trunc('week', turns.made_at at time zone coalesce(person.time_zone, 'UTC'))::date as week_from,
       sum(turns.moved) as moved,
       sum(turns.opening) as openings
from turns
join users person on person.id = turns.user_id
where turns.made_at >= :'since'
group by person.name, person.time_zone, week_from
having sum(turns.opening) > 0
order by week_from, person.name
