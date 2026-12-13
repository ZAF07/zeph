-- Understand Journeys ending Aware, Revised, Rejected, Inconclusive or Paused, per User per week (weeks start Monday, in the User's time zone)
-- Good: more Aware and Revised than Rejected; Inconclusive and Paused now and then. Aware: Formulation recognised. Revised: rewritten (latest revision only; the Journey stays in Explore it together). Rejected: Set aside for good. Inconclusive: resting until new matching words (latest only, gone once it wakes). Paused: a rest that isn't Inconclusive (latest only). Inconclusive is "n/a" while prod has no such column (before release).
with column_kept as (
  select count(*) > 0 as has_inconclusive
  from information_schema.columns
  where table_name = 'journeys' and column_name = 'inconclusive_at'
),
understand as (
  select journey.user_id,
         journey.paused_at,
         (to_jsonb(journey) ->> 'inconclusive_at')::timestamptz as inconclusive_at,
         formulation.recognised_at,
         formulation.revised_at,
         formulation.rejected_at
  from journeys journey
  join formulations formulation on formulation.id = journey.formulation_id
  where journey.stage = 'understand'
),
ends as (
  select user_id, recognised_at as ended_at, 'aware' as ending
  from understand where recognised_at is not null
  union all
  select user_id, revised_at, 'revised'
  from understand where revised_at is not null
  union all
  select user_id, rejected_at, 'rejected'
  from understand where rejected_at is not null
  union all
  select user_id, inconclusive_at, 'inconclusive'
  from understand where inconclusive_at is not null
  union all
  select user_id, paused_at, 'paused'
  from understand
  where paused_at is not null and paused_at is distinct from inconclusive_at
)
select person.name,
       coalesce(person.time_zone, 'UTC') as time_zone,
       date_trunc('week', ends.ended_at at time zone coalesce(person.time_zone, 'UTC'))::date as week_from,
       count(*) filter (where ends.ending = 'aware') as aware,
       count(*) filter (where ends.ending = 'revised') as revised,
       count(*) filter (where ends.ending = 'rejected') as rejected,
       case when column_kept.has_inconclusive
            then (count(*) filter (where ends.ending = 'inconclusive'))::text
            else 'n/a' end as inconclusive,
       count(*) filter (where ends.ending = 'paused') as paused
from ends
join users person on person.id = ends.user_id
cross join column_kept
where ends.ended_at >= :'since'
group by person.id, person.name, person.time_zone, week_from, column_kept.has_inconclusive
order by week_from, person.name
