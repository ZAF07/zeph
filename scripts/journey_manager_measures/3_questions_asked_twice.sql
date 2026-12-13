-- Journey questions asked twice on the same Journey, per User per week (weeks start Monday, in the User's time zone)
-- Good: none. Counts Understand replies that ask a Journey question (a Stage Plan that got a reply and asks its question now; a plan for a text superseded by the next one is left out). Asked twice: an earlier such reply on the same Journey asked the same question, or one with the same words (ignoring case and punctuation). A reworded repeat is not caught: read the turns. Journey questions are kept from release on; before that the table is missing and the script prints "n/a".
with replied as (
  select distinct plan.id, plan.user_id, plan.journey_id, plan.made_at,
         question.id as question_id,
         regexp_replace(lower(question.question), '[^a-z0-9]+', ' ', 'g') as words
  from stage_plans plan
  join journey_questions question
    on question.id = cast(plan.form ->> 'question_id' as uuid)
  join conversation_messages incoming on incoming.id = plan.message_id
  join conversation_messages reply
    on reply.conversation_id = plan.conversation_id
   and reply.direction = 'outgoing'
   and reply.position > incoming.position
  where (plan.form ->> 'question_now')::boolean
    and not exists (
      select 1
      from conversation_messages next_text
      where next_text.conversation_id = plan.conversation_id
        and next_text.direction = 'incoming'
        and next_text.position > incoming.position
        and next_text.position < reply.position
    )
),
counted as (
  select later.user_id,
         later.made_at,
         exists (
           select 1
           from replied earlier
           where earlier.journey_id = later.journey_id
             and earlier.made_at < later.made_at
             and (earlier.question_id = later.question_id or earlier.words = later.words)
         ) as repeated
  from replied later
  where later.made_at >= :'since'
)
select person.name,
       coalesce(person.time_zone, 'UTC') as time_zone,
       date_trunc('week', counted.made_at at time zone coalesce(person.time_zone, 'UTC'))::date as week_from,
       sum(counted.repeated::int) as asked_twice,
       count(*) as questions_asked
from counted
join users person on person.id = counted.user_id
group by person.id, person.name, person.time_zone, week_from
order by week_from, person.name
