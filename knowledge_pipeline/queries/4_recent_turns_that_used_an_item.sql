-- The 5 most recent turns that used an item: the picked entries and the planner's knowledge point next to the reply sent (all time)
-- Good: each item fits what the User said, and its point reaches the reply unchanged. Read it on screen only: never paste it anywhere.
with used as (
  select
    'casual' as plan,
    casual.made_at,
    casual.conversation_id,
    (
      select string_agg(entry ->> 'name', ', ')
      from jsonb_array_elements(casual.form -> 'knowledge' -> 'entries') entry
    ) as knowledge,
    nullif(casual.form -> 'knowledge' ->> 'point', '') as knowledge_point
  from casual_plans casual
  where jsonb_typeof(casual.form -> 'knowledge') = 'object'
  union all
  select
    stage.step as plan,
    stage.made_at,
    stage.conversation_id,
    (
      select string_agg(item.name, ', ')
      from jsonb_array_elements_text(stage.form -> 'knowledge') picked
      join knowledge_versions version on version.id = picked::uuid
      join knowledge_items item on item.id = version.knowledge_item_id
    ) as knowledge,
    null as knowledge_point
  from stage_plans stage
  where jsonb_array_length(stage.form -> 'knowledge') > 0
)
select
  used.made_at,
  used.plan,
  used.knowledge,
  used.knowledge_point,
  (
    select string_agg(reply.content, ' / ' order by reply.sent_at)
    from conversation_messages reply
    where reply.conversation_id = used.conversation_id
      and reply.direction = 'outgoing'
      and reply.kind = 'text'
      and reply.sent_at >= used.made_at
      and reply.sent_at < coalesce(
        (
          select min(next_text.sent_at)
          from conversation_messages next_text
          where next_text.conversation_id = used.conversation_id
            and next_text.direction = 'incoming'
            and next_text.sent_at > used.made_at
        ),
        'infinity'
      )
  ) as reply_sent
from used
order by used.made_at desc
limit 5
