-- Understand turns per state, with turns spent in Explore it together, per User per week (weeks start Monday, in the User's time zone)
-- Good: once a Formulation is shared, Explore it together holds most turns, a few per Journey, not dozens. Counts Stage Plans on Understand Journeys that got a reply, by the state they were in: get_context, share, explore_together, aware (before release: explore, share, validate, recognise; Validate became Explore it together).
with replied as (
  select distinct plan.id, plan.user_id, plan.journey_id, plan.step, plan.made_at
  from stage_plans plan
  join journeys journey on journey.id = plan.journey_id
  join conversation_messages incoming on incoming.id = plan.message_id
  join conversation_messages reply
    on reply.conversation_id = plan.conversation_id
   and reply.direction = 'outgoing'
   and reply.position > incoming.position
  where plan.made_at >= :'since'
    and journey.stage = 'understand'
    and not exists (
      select 1
      from conversation_messages next_text
      where next_text.conversation_id = plan.conversation_id
        and next_text.direction = 'incoming'
        and next_text.position > incoming.position
        and next_text.position < reply.position
    )
)
select person.name,
       coalesce(person.time_zone, 'UTC') as time_zone,
       date_trunc('week', replied.made_at at time zone coalesce(person.time_zone, 'UTC'))::date as week_from,
       replied.step as state,
       count(*) as turns,
       count(distinct replied.journey_id) as journeys
from replied
join users person on person.id = replied.user_id
group by person.id, person.name, person.time_zone, week_from, replied.step
order by week_from, person.name, replied.step
