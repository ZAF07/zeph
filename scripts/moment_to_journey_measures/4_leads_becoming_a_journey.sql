-- Leads becoming a Journey: Journeys made since a Lead, whose Pattern has an Observation from the chat that held the Lead, per User per week (weeks start Monday, in the User's time zone)
-- Good: rises as Leads find a 2nd Occasion (Fauziah's daughter and twin topic never became one, 10-11 Dec 2026). Until a Pattern records the Lead it came from (moment-to-journey issue 06), this is the closest link.
with lead_chats as (
  select distinct plan.user_id, plan.conversation_id, min(plan.made_at) over (partition by plan.conversation_id) as set_at
  from casual_plans plan
  where plan.form -> 'learning_aim' ->> 'purpose' = 'lead'
),
journeys_from_leads as (
  select distinct journey.id, journey.user_id, journey.created_at
  from journeys journey
  join formulations formulation on formulation.id = journey.formulation_id
  join pattern_evidence evidence on evidence.pattern_id = formulation.pattern_id
  join observations observation on observation.id = evidence.observation_id
  join lead_chats on lead_chats.conversation_id = observation.conversation_id
  where journey.created_at >= lead_chats.set_at
)
select person.name,
       coalesce(person.time_zone, 'UTC') as time_zone,
       date_trunc('week', journeys_from_leads.created_at at time zone coalesce(person.time_zone, 'UTC'))::date as week_from,
       count(*) as journeys_from_leads
from journeys_from_leads
join users person on person.id = journeys_from_leads.user_id
where journeys_from_leads.created_at >= :'since'
group by person.name, person.time_zone, week_from
order by week_from, person.name
