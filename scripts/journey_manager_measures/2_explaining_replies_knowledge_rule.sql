-- Understand plans by how they met the knowledge rule: ok, retried, web, fallback, per User per week (weeks start Monday, in the User's time zone)
-- Good: mostly ok; retried now and then; web and fallback rare (each is a knowledge gap, also kept as a gap note). Counts Stage Plans the rule was applied to (journey-manager issue 04); "n/a" for a week with none, since plans saved before release don't have it.
select person.name,
       coalesce(person.time_zone, 'UTC') as time_zone,
       date_trunc('week', plan.made_at at time zone coalesce(person.time_zone, 'UTC'))::date as week_from,
       case when count(plan.form ->> 'knowledge_rule') = 0 then 'n/a'
            else (count(*) filter (where plan.form ->> 'knowledge_rule' = 'ok'))::text end as ok,
       case when count(plan.form ->> 'knowledge_rule') = 0 then 'n/a'
            else (count(*) filter (where plan.form ->> 'knowledge_rule' = 'retried'))::text end as retried,
       case when count(plan.form ->> 'knowledge_rule') = 0 then 'n/a'
            else (count(*) filter (where plan.form ->> 'knowledge_rule' = 'web'))::text end as web,
       case when count(plan.form ->> 'knowledge_rule') = 0 then 'n/a'
            else (count(*) filter (where plan.form ->> 'knowledge_rule' = 'fallback'))::text end as fallback,
       count(*) as understand_plans
from stage_plans plan
join journeys journey on journey.id = plan.journey_id
join users person on person.id = plan.user_id
where plan.made_at >= :'since'
  and journey.stage = 'understand'
group by person.name, person.time_zone, week_from
order by week_from, person.name
