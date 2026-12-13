-- Knowledge offered on Journeys and how it landed, per User per week (weeks start Monday, in the User's time zone)
-- Good: most offers land, few don't. From Journey memory's knowledge offered (logged when the reply is sent; landed, did not land or no reaction). Kept from release on; before that the table is missing and the script prints "n/a".
select person.name,
       coalesce(person.time_zone, 'UTC') as time_zone,
       date_trunc('week', offered.offered_at at time zone coalesce(person.time_zone, 'UTC'))::date as week_from,
       count(*) filter (where offered.landed = 'landed') as landed,
       count(*) filter (where offered.landed = 'did_not_land') as did_not_land,
       count(*) filter (where offered.landed = 'no_reaction') as no_reaction,
       count(*) as offered,
       string_agg(distinct offered.name, ', ') filter (where offered.landed = 'landed') as items_that_landed
from journey_knowledge_offered offered
join users person on person.id = offered.user_id
where offered.offered_at >= :'since'
group by person.id, person.name, person.time_zone, week_from
order by week_from, person.name
