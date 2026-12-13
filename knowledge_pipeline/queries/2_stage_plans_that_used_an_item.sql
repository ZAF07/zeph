-- Understand, Reflect and Act stage plans that used an item, by the stage each plan was made in (since the --since day)
-- Good: most plans use an item, well above 5 of 24 (to 10 Dec 2026): Understand its Formulation's item from Share on, Reflect and Act a linked one.
with plan_in_stage as (
  select
    plan.form,
    case
      when plan.step in ('get_context', 'share', 'explore_together', 'aware') then 'understand'
      when plan.step in ('meaning', 'origins', 'costs_and_gains', 'links', 'what_i_see_now') then 'reflect'
      when plan.step in ('choose_a_change', 'pick_a_practice', 'plan', 'try_and_follow_up', 'review') then 'act'
      else plan.step
    end as stage
  from stage_plans plan
  where plan.made_at >= :'since'
)
select
  stage,
  count(*) filter (where jsonb_array_length(form -> 'knowledge') > 0) as used_an_item,
  count(*) as plans
from plan_in_stage
group by stage
order by stage
