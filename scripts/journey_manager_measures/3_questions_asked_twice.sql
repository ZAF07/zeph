-- Journey questions asked twice on the same Journey, per User per week (weeks start Monday, in the User's time zone)
-- Good: none. A question counts when an earlier question on the same Journey, already asked, has the same words (ignoring case and punctuation); the week is the second ask's. A reworded repeat is not caught: read the turns. Journey questions are kept from release on; before that the table is missing and the script prints "n/a".
with asked as (
  select question.user_id,
         question.journey_id,
         question.asked_at,
         regexp_replace(lower(question.question), '[^a-z0-9]+', ' ', 'g') as words
  from journey_questions question
  where question.asked_at is not null
),
counted as (
  select later.user_id,
         later.asked_at,
         exists (
           select 1
           from asked earlier
           where earlier.journey_id = later.journey_id
             and earlier.words = later.words
             and earlier.asked_at < later.asked_at
         ) as repeated
  from asked later
  where later.asked_at >= :'since'
)
select person.name,
       coalesce(person.time_zone, 'UTC') as time_zone,
       date_trunc('week', counted.asked_at at time zone coalesce(person.time_zone, 'UTC'))::date as week_from,
       sum(counted.repeated::int) as asked_twice,
       count(*) as questions_asked
from counted
join users person on person.id = counted.user_id
group by person.name, person.time_zone, week_from
order by week_from, person.name
