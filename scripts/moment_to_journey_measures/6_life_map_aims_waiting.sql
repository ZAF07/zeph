-- Life Map aims waiting more than 3 chats: waiting Life Map Curiosities with more than 3 Conversations since they were saved or last asked, per User now
-- Good: about 0; one that waited 3 chats gets the first free Opening.
select person.name,
       coalesce(person.time_zone, 'UTC') as time_zone,
       count(*) as waiting_over_3_chats,
       max(chats.since_saved) as most_chats_waited
from curiosities curiosity
join users person on person.id = curiosity.user_id
cross join lateral (
  select count(*) as since_saved
  from conversations conversation
  where conversation.user_id = curiosity.user_id
    and conversation.started_at > coalesce(curiosity.raised_at, curiosity.created_at)
) chats
where curiosity.purpose = 'life_map'
  and curiosity.state = 'waiting'
  and chats.since_saved > 3
group by person.name, person.time_zone
order by person.name
