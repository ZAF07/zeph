-- Understand, Reflect and Act stage plans that used an item, by stage (since the --since day)
-- Good: most plans use an item, well above 5 of 24 (to 10 Dec 2026): Understand its Formulation's item from Share on, Reflect and Act a linked one.
select
  journey.stage,
  count(*) filter (where jsonb_array_length(plan.form -> 'knowledge') > 0) as used_an_item,
  count(*) as plans
from stage_plans plan
join journeys journey on journey.id = plan.journey_id
where plan.made_at >= :'since'
group by journey.stage
order by journey.stage
