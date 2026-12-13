-- Understand replies that only asked, and replies built on knowledge, per User per week (weeks start Monday, in the User's time zone)
-- Good: few only-asked, most built on knowledge (zaf's 13:05 chat on 11 Dec 2026: 0 of 9 built on knowledge). Counts Stage Plans on Understand Journeys that got a reply (a plan for a text superseded by the next one is left out). Only asked: one of Zeph's messages for it holds a "?" and the plan made no knowledge point and used no web source. Built on knowledge: the plan made a knowledge point or used a web source. Works on plans saved before release too.
with plan_replies as (
  select plan.id,
         plan.user_id,
         plan.made_at,
         plan.form,
         reply.content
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
),
replies as (
  select id,
         user_id,
         made_at,
         bool_or(content like '%?%') as asked,
         (
           coalesce(min(form ->> 'knowledge_point'), '') <> ''
           or coalesce(min(form ->> 'web_source_url'), '') <> ''
         ) as built_on_knowledge
  from plan_replies
  group by id, user_id, made_at
)
select person.name,
       coalesce(person.time_zone, 'UTC') as time_zone,
       date_trunc('week', replies.made_at at time zone coalesce(person.time_zone, 'UTC'))::date as week_from,
       sum((replies.asked and not replies.built_on_knowledge)::int) as only_asked,
       sum(replies.built_on_knowledge::int) as built_on_knowledge,
       count(*) as understand_replies
from replies
join users person on person.id = replies.user_id
group by person.id, person.name, person.time_zone, week_from
order by week_from, person.name
