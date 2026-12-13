-- Understand replies by how they met the knowledge rule: ok, retried, web, fallback, per User per week (weeks start Monday, in the User's time zone)
-- Good: mostly ok; retried now and then; web and fallback rare (each is a knowledge gap, also kept as a gap note of kind missing_knowledge). Counts Stage Plans on Understand Journeys that got a reply (a plan for a text superseded by the next one is left out); rule_applied counts those the rule was applied to (journey-manager issue 04). "n/a" for a week whose replies all came before the first plan that kept the rule (before release); after that a week with none says 0.
with replied as (
  select distinct plan.id, plan.user_id, plan.made_at, plan.form ->> 'knowledge_rule' as knowledge_rule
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
rule_kept as (
  select min(made_at) as first_kept_at
  from stage_plans
  where form ->> 'knowledge_rule' is not null
),
counted as (
  select replied.user_id,
         date_trunc('week', replied.made_at at time zone coalesce(person.time_zone, 'UTC'))::date as week_from,
         count(*) filter (where replied.knowledge_rule = 'ok') as ok,
         count(*) filter (where replied.knowledge_rule = 'retried') as retried,
         count(*) filter (where replied.knowledge_rule = 'web') as web,
         count(*) filter (where replied.knowledge_rule = 'fallback') as fallback,
         count(replied.knowledge_rule) as rule_applied,
         count(*) as understand_replies,
         max(replied.made_at) as last_reply_at
  from replied
  join users person on person.id = replied.user_id
  group by replied.user_id, week_from
),
marked as (
  select counted.*,
         rule_kept.first_kept_at is null
           or counted.last_reply_at < rule_kept.first_kept_at as before_release
  from counted
  cross join rule_kept
)
select person.name,
       coalesce(person.time_zone, 'UTC') as time_zone,
       marked.week_from,
       case when marked.before_release then 'n/a' else marked.ok::text end as ok,
       case when marked.before_release then 'n/a' else marked.retried::text end as retried,
       case when marked.before_release then 'n/a' else marked.web::text end as web,
       case when marked.before_release then 'n/a' else marked.fallback::text end as fallback,
       case when marked.before_release then 'n/a' else marked.rule_applied::text end as rule_applied,
       marked.understand_replies
from marked
join users person on person.id = marked.user_id
order by marked.week_from, person.name
