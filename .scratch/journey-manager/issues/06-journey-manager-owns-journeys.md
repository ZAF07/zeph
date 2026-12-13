# 06 — The Journey Manager owns Journeys; Casual stays Casual

Status: in-progress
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

## Comments

### Plan (13 Dec 2026, worktree `journey-manager-06-owns-journeys`)

- **Journey Manager** (`core/journey_manager.py`, `JourneyManager`): moves in the Due Journey pick (`DueJourneyFinder`; `due_journeys.py` goes), the Director's Journey list (Journeys, names, the owed summary, a natural stop, the current Journey), the weekly cap (`journey_cap_reached`), the due count at Conversation end (`count_due_conversations`) and starting/inviting (`JourneySteering.record_invitation` / `record_taken`). Behaviour unchanged; the Director, Check-ins, the Stage Planners and Conversation end call it.
- **Director**: shown no step names or "ready to share" (Journey bookkeeping); its prompt drops the per-step text and answers `"direction": "casual" | "journey"` with the Journey's number; code takes the stage from the Journey. The old stage answers still read (prod's prompt may be Admin-edited). Safety stays code's (Overwhelmed or Safeguard → Casual with no call).
- **Casual Planner**: the Held Journey note names the Journey only (no step, no earlier asks and answers); the Casual reply does no Journey work and asks nothing about it. No Casual path records a Journey ask (World test pins it).
- **Conversation-end judging for Understand**: the call is shown their messages on Casual turns; an Understand state change (Aware, Revised, Rejected) is applied only when its words are from a Casual turn. A Journey turn (Understand, or one its Stage Planner held back: new `directions.held_back` column) was judged by the Journey check. Share is no longer reached at Conversation end (only once the sharing reply is sent, PRD 45). Rests (no, a time, brush-offs) are judged as today: the check doesn't judge rests. The judging prompt gets the new state names.
- Prompts reloaded unless edited (Director, Casual Planner, Journey judging); hand-merge steps in the deploy guide when prod's are edited.

### Evidence (13 Dec 2026)

- `/run` (worktree backend, real models with every model on DeepSeek Flash in the worktree DB only, load-test chat channel, a seeded look-alike Understand Journey at Explore it together; 13 Dec 2026, 14:30–14:33 SGT, Asia/Singapore). Model Call Log per turn:
  1. "Morning. I'm sick today, stuck in bed with a fever" → Casual (code: Overwhelmed): safeguard, understanding, knowledge_fit_check, `casual_planner`, reply. No journey_check, no Stage Planner; 0 Journey asks.
  2. "Nah I'm good to go on. Funny thing, my manager just texted asking me to cover the weekend again…" → Director picked the Journey (Understand, "Due Journey… at a calm opening"): `conversation_director`, `journey_check`, knowledge_fit_check, `understand_stage_planner`, reply. 1 Journey ask, kept after the send.
  3. "ugh my soup is getting cold, gonna eat and nap" → Casual: understanding, `casual_planner`; its reply call got a 400 from OpenRouter (adapter/provider side, not this change), so no reply was sent for that turn.
  4. "lol yeah. ok soup first, bbl" → Director picked Casual ("closing to eat and nap… the Journey waits"): `conversation_director`, `casual_planner`, reply. Still 1 Journey ask.
