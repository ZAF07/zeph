-- Journey replies whose plan made a point from a Knowledge Item, per User per week (weeks start Monday, in the User's time zone)
-- Good: most Journey replies (zaf's 13:05 chat on 11 Dec 2026: 0 of 9). Counts Stage Plans with a knowledge point; code still keeps the possible reason's own point out at Explore and on Share's ask.
select person.name,
       coalesce(person.time_zone, 'UTC') as time_zone,
       date_trunc('week', plan.made_at at time zone coalesce(person.time_zone, 'UTC'))::date as week_from,
       plan.step,
       sum((coalesce(plan.form ->> 'knowledge_point', '') <> '')::int) as used_knowledge,
       count(*) as journey_replies
from stage_plans plan
join users person on person.id = plan.user_id
where plan.made_at >= :'since'
group by person.name, person.time_zone, week_from, plan.step
order by week_from, person.name, plan.step
