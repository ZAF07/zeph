-- Question-led Journey replies two in a row, per User per week (weeks start Monday, in the User's time zone)
-- Good: none (zaf's 13:05 chat on 11 Dec 2026: 5). Only Stage Plans that got a reply count (a plan for a text superseded by the next one is left out). A reply is question-led when one of Zeph's messages sent for it holds a "?"; "in a row" is the Journey's reply before it in the same Conversation, as the rule reads it. Replies whose Messages were deleted are not counted.
with plan_replies as (
  select plan.user_id,
         plan.journey_id,
         plan.conversation_id,
         plan.made_at,
         plan.position,
         reply.content
  from stage_plans plan
  join conversation_messages incoming on incoming.id = plan.message_id
  join conversation_messages reply
    on reply.conversation_id = plan.conversation_id
   and reply.direction = 'outgoing'
   and reply.position > incoming.position
  where plan.made_at >= :'since'
    and not exists (
      select 1
      from conversation_messages next_text
      where next_text.conversation_id = plan.conversation_id
        and next_text.direction = 'incoming'
        and next_text.position > incoming.position
        and next_text.position < reply.position
    )
),
journey_replies as (
  select user_id,
         journey_id,
         conversation_id,
         made_at,
         position,
         bool_or(content like '%?%') as asked
  from plan_replies
  group by user_id, journey_id, conversation_id, made_at, position
),
in_order as (
  select journey_replies.*,
         lag(asked) over (
           partition by conversation_id, journey_id order by position
         ) as asked_before
  from journey_replies
)
select person.name,
       coalesce(person.time_zone, 'UTC') as time_zone,
       date_trunc('week', in_order.made_at at time zone coalesce(person.time_zone, 'UTC'))::date as week_from,
       sum((in_order.asked and coalesce(in_order.asked_before, false))::int) as asked_two_in_a_row,
       sum(in_order.asked::int) as question_led,
       count(*) as journey_replies
from in_order
join users person on person.id = in_order.user_id
group by person.name, person.time_zone, week_from
order by week_from, person.name
