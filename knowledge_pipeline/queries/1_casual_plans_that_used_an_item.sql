-- Casual plans that used an item, out of those whose planner was shown candidates (since the --since day)
-- Good: well above 1 of 75 (6-10 Dec 2026). A low share with off-topic candidates shown is a search problem, not the planner.
with shown as (
  select count(*) as shown_candidates
  from model_calls
  where step = 'casual_planner'
    and error is null
    and started_at >= :'since'
    and content #>> '{history,-1,text}' ~ (
      chr(10) || '[[]1[]] [^' || chr(10) || ']+ [(](construct|mechanism|concept|practice)[)]'
    )
),
used as (
  select count(*) as used_an_item
  from casual_plans
  where made_at >= :'since'
    and jsonb_typeof(form -> 'knowledge') = 'object'
)
select used.used_an_item, shown.shown_candidates
from used, shown
