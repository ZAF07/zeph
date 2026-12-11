-- Offer a perspective picked, and its Move Outcomes, per User per week (weeks start Monday, in the User's time zone)
-- Good: picked where they are working something out, and mostly helped. Picked counts Stage Plans and Casual Plans that lead or support with it; Move Outcomes kept before knowledge-led-replies issue 03 deployed judge Casual Moves only.
with moments as (
  select plan.user_id, plan.made_at, 1 as picked, 0 as helped, 0 as mixed, 0 as didnt_help
  from stage_plans plan
  where 'Offer a perspective' in (plan.form ->> 'lead_move', plan.form ->> 'support_move')
  union all
  select plan.user_id, plan.made_at, 1, 0, 0, 0
  from casual_plans plan
  where 'Offer a perspective' in (plan.lead_move, plan.support_move)
  union all
  select outcome.user_id,
         outcome.made_at,
         0,
         (outcome.result = 'helped')::int,
         (outcome.result = 'mixed')::int,
         (outcome.result = 'didnt_help')::int
  from move_outcomes outcome
  where outcome.move = 'Offer a perspective'
)
select person.name,
       coalesce(person.time_zone, 'UTC') as time_zone,
       date_trunc('week', moments.made_at at time zone coalesce(person.time_zone, 'UTC'))::date as week_from,
       sum(moments.picked) as picked,
       sum(moments.helped) as helped,
       sum(moments.mixed) as mixed,
       sum(moments.didnt_help) as didnt_help
from moments
join users person on person.id = moments.user_id
where moments.made_at >= :'since'
group by person.name, person.time_zone, week_from
order by week_from, person.name
