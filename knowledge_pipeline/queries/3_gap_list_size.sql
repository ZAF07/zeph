-- Gap list size: Patterns the Formulation step checked, with no Formulation, not faded (all time)
-- Good: it shrinks as new items are built and old Patterns are re-checked (about 74 on 10 Dec 2026).
select count(*) as gaps
from patterns pattern
where pattern.formulation_checked_at is not null
  and pattern.status <> 'faded'
  and not exists (
    select 1 from formulations formulation
    where formulation.pattern_id = pattern.id
  )
