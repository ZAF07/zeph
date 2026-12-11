-- Promised Topics raised (by a reply, a Check-in or a named-time send), and ones still waiting after their chosen day, per User per week (weeks start Monday, in the User's time zone)
-- Good: missed is 0 (Fauziah's family topic was raised 0 of 1 times on its day, 11 Dec 2026). Needs migration 0183 on prod.
with raised as (
  select plan.user_id, plan.made_at as at_time, 'raised' as what
  from casual_plans plan
  cross join lateral jsonb_array_elements(coalesce(plan.form -> 'curiosities', '[]'::jsonb)) item
  where (item ->> 'promised')::boolean
  union all
  select check_in.user_id, check_in.decided_at, 'raised'
  from check_ins check_in
  where check_in.opener = 'promised_topic' and check_in.outcome = 'sent'
  union all
  select follow_up.user_id, follow_up.decided_at, 'raised'
  from journey_follow_ups follow_up
  where follow_up.curiosity_id is not null
  union all
  select curiosity.user_id, curiosity.created_at, 'missed'
  from curiosities curiosity
  join users person on person.id = curiosity.user_id
  where curiosity.promised
    and curiosity.state = 'waiting'
    and curiosity.raise_from is not null
    and curiosity.raise_from::date < (now() at time zone coalesce(person.time_zone, 'UTC'))::date
)
select person.name,
       coalesce(person.time_zone, 'UTC') as time_zone,
       date_trunc('week', raised.at_time at time zone coalesce(person.time_zone, 'UTC'))::date as week_from,
       count(*) filter (where raised.what = 'raised') as raised,
       count(*) filter (where raised.what = 'missed') as missed
from raised
join users person on person.id = raised.user_id
where raised.at_time >= :'since' or raised.what = 'missed'
group by person.name, person.time_zone, week_from
order by week_from, person.name
