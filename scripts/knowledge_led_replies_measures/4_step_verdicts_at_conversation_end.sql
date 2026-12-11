-- Understand step verdicts applied at Conversation end, per User per week (weeks start Monday, in the User's time zone)
-- Good: every step settled in the chat (zaf on 11 Dec 2026: 0). A verdict is at Conversation end when it lands 10 minutes or more after the User's own last text before it (the Step Check lands seconds after a reply): an Understand step reached, a Formulation revised (latest revision only) or rejected (a reaction can also reject one). A rough guide, not an exact split.
with verdicts as (
  select journey.user_id, step.reached_at as applied_at, 'reached' as verdict
  from journey_steps step
  join journeys journey on journey.id = step.journey_id
  where step.stage = 'understand' and step.reached_at is not null
  union all
  select formulation.user_id, formulation.revised_at, 'revised'
  from formulations formulation
  where formulation.revised_at is not null
  union all
  select formulation.user_id, formulation.rejected_at, 'rejected'
  from formulations formulation
  where formulation.rejected_at is not null
),
timed as (
  select verdicts.*,
         (
           select max(message.sent_at)
           from conversation_messages message
           join conversations conversation on conversation.id = message.conversation_id
           where conversation.user_id = verdicts.user_id
             and message.direction = 'incoming'
             and message.sent_at <= verdicts.applied_at
         ) as last_message_at
  from verdicts
  where verdicts.applied_at >= :'since'
)
select person.name,
       coalesce(person.time_zone, 'UTC') as time_zone,
       date_trunc('week', timed.applied_at at time zone coalesce(person.time_zone, 'UTC'))::date as week_from,
       sum((timed.applied_at - timed.last_message_at >= interval '10 minutes')::int) as at_conversation_end,
       count(*) as all_verdicts,
       string_agg(distinct timed.verdict, ', ') filter (
         where timed.applied_at - timed.last_message_at >= interval '10 minutes'
       ) as kinds_at_end
from timed
join users person on person.id = timed.user_id
group by person.name, person.time_zone, week_from
order by week_from, person.name
