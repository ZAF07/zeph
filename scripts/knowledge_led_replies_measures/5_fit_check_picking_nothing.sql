-- Knowledge Fit Check picking nothing, per User per week (weeks start Monday, in the User's time zone)
-- Good: rare on a real topic. Read from the Model Call Log's kept answer, so only Users whose calls keep full content (Admins) are counted.
select person.name,
       coalesce(person.time_zone, 'UTC') as time_zone,
       date_trunc('week', model_call.started_at at time zone coalesce(person.time_zone, 'UTC'))::date as week_from,
       sum((translate(model_call.content ->> 'response', ' ' || chr(10), '') like '%"fits":[]%')::int) as picked_nothing,
       count(*) as fit_checks
from model_calls model_call
join users person on person.id = model_call.user_id
where model_call.step = 'knowledge_fit_check'
  and model_call.content is not null
  and model_call.started_at >= :'since'
group by person.name, person.time_zone, week_from
order by week_from, person.name
