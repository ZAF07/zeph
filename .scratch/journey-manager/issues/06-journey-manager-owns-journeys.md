# 06 — The Journey Manager owns Journeys; Casual stays Casual

Status: ready-for-agent
Type: feature
Track: B
Blocked by: 01
Grill: Q3 (Conversation-end judging), Q8
PRD stories: 46–52

## Parent

`.scratch/journey-manager/PRD.md`

## What to build

- **Move Journey ownership into the Journey Manager** (the module from 01): the Due Journey pick, the current Journey for the Conversation (one per Conversation), starting, inviting, rests, the weekly cap. Behaviour stays the same; this is a move, with the Director asking the Journey Manager which Journey is current.
- **The Director** only picks Casual, Journey or safety per message. Remove any Journey bookkeeping left in it (prompt and code; Track B owns the Director prompt).
- **The Casual Planner never asks Journey questions:** it is shown no Journey asks, no Validate-style "does it ring true" aim, and a Casual reply is never recorded as raising a Journey step. Coming back to a Journey goes through the Director at an Opening (Zeph leads, ADR-0046).
- **Conversation-end Journey judging for Understand** judges only Journey talk on Casual turns of that Conversation, with the Journey check's rules and code (01), so a turn the check already judged is not judged again.

## Acceptance criteria

- [ ] Due Journey behaviour unchanged (existing Due Journey tests pass, moved to the Journey Manager)
- [ ] "Morning, I'm sick" → Casual reply with no Journey ask; "Nah I'm good to go on" → the Journey is planned from its state (World test)
- [ ] A Casual reply never raises a Journey step (World test)
- [ ] At Conversation end, a Casual-turn "it fits, like with my girlfriend" moves the Journey; a turn the check already judged is not judged again (Conversation-end test)
- [ ] `/run`: a scripted chat that switches Casual → Journey → Casual shows the right planner each turn in the Model Call Log
