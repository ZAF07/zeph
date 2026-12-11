-- Leads, and Leads that found a 2nd Occasion within 2 chats, per User per week (weeks start Monday, in the User's time zone)
-- Good: most Leads find a 2nd Occasion, in the same chat or within 2 later ones. A Lead found in its own chat has its learning aim learned there; a carried one closes learned after at most 2 tries. Needs migration 0181 on prod.
with events as (
  select plan.user_id,
         min(plan.made_at) as at_time,
         'lead' as what,
         bool_or(plan.form -> 'learning_aim' ->> 'status' = 'learned') as found
  from casual_plans plan
  where plan.form -> 'learning_aim' ->> 'purpose' = 'lead'
    and plan.form -> 'learning_aim' ->> 'curiosity_id' is null
  group by plan.user_id, plan.conversation_id
  union all
  select curiosity.user_id, curiosity.raised_at, 'found_later', true
  from curiosities curiosity
  where curiosity.purpose = 'lead'
    and curiosity.outcome = 'learned'
    and curiosity.times_raised <= 2
)
select person.name,
       coalesce(person.time_zone, 'UTC') as time_zone,
       date_trunc('week', events.at_time at time zone coalesce(person.time_zone, 'UTC'))::date as week_from,
       count(*) filter (where events.what = 'lead') as leads,
       count(*) filter (where events.what = 'lead' and events.found) as found_in_their_chat,
       count(*) filter (where events.what = 'found_later') as found_in_a_later_chat
from events
join users person on person.id = events.user_id
where events.at_time >= :'since'
group by person.name, person.time_zone, week_from
order by week_from, person.name
