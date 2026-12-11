-- Hold-backs logged with no valid reason (Casual at an Opening, a Lead, a Stage Planner), per User per week (weeks start Monday, in the User's time zone)
-- Good: about 0. Code asks once more before logging one, so each is a reply that still held back after the retry.
with held as (
  select plan.user_id, plan.made_at as at_time, 'casual_opening' as what
  from casual_plans plan
  where plan.form ->> 'opening' = 'held_back_without_valid_reason'
  union all
  select plan.user_id, plan.made_at, 'lead'
  from casual_plans plan
  where (plan.form ->> 'lead_held_back_without_reason')::boolean
  union all
  select direction.user_id, direction.made_at, 'stage_planner'
  from directions direction
  where direction.reason like 'Stage Planner held back without a valid reason%'
)
select person.name,
       coalesce(person.time_zone, 'UTC') as time_zone,
       date_trunc('week', held.at_time at time zone coalesce(person.time_zone, 'UTC'))::date as week_from,
       count(*) filter (where held.what = 'casual_opening') as casual_openings,
       count(*) filter (where held.what = 'lead') as leads,
       count(*) filter (where held.what = 'stage_planner') as stage_planners
from held
join users person on person.id = held.user_id
where held.at_time >= :'since'
group by person.name, person.time_zone, week_from
order by week_from, person.name
