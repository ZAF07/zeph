-- Journey replies whose plan made a point from a Knowledge Item, per User per week (weeks start Monday, in the User's time zone)
-- Good: most Journey replies (zaf's 13:05 chat on 11 Dec 2026: 0 of 9). Counts Stage Plans that got a reply (a plan for a text superseded by the next one is left out) and have a knowledge point; code may still keep the point out (the possible reason's own item before Share's yes, while Overwhelmed).
select person.name,
       coalesce(person.time_zone, 'UTC') as time_zone,
       date_trunc('week', plan.made_at at time zone coalesce(person.time_zone, 'UTC'))::date as week_from,
       plan.step,
       sum((coalesce(plan.form ->> 'knowledge_point', '') <> '')::int) as used_knowledge,
       count(*) as journey_replies
from stage_plans plan
join conversation_messages incoming on incoming.id = plan.message_id
join users person on person.id = plan.user_id
where plan.made_at >= :'since'
  and exists (
    select 1
    from conversation_messages reply
    where reply.conversation_id = plan.conversation_id
      and reply.direction = 'outgoing'
      and reply.position > incoming.position
      and not exists (
        select 1
        from conversation_messages next_text
        where next_text.conversation_id = plan.conversation_id
          and next_text.direction = 'incoming'
          and next_text.position > incoming.position
          and next_text.position < reply.position
      )
  )
group by person.name, person.time_zone, week_from, plan.step
order by week_from, person.name, plan.step
