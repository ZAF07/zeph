# 03 — Life Map: what Zeph knows and what's missing, per life area

Status: ready-for-agent
Track: B
Blocked by: —

## Parent

`../PRD.md`: "Life Map", "Dashboard" (Memories); user stories 71–77, 102, 104, 105. `../GRILL.md`: D9, D20, D25 (Memories part), D12 (remove "What helps you").

## Why

Memory Categories file facts by **kind** (Challenges, Goals, Life details, Preferences, Relationships, Values & beliefs, What helps), not by **part of life**. Zeph can't answer "what do I know about their work life, and what's missing?". Fill a gap picks the category with the fewest items, which finds missing kinds, not missing parts of life.

## What to build

- **Life areas, fixed in code**: work and career, family, partner, friends, health, money, home, interests, goals and ambitions, values. Each with a **checklist of what a close friend would know** (write 3–6 points per area; e.g. Work: what they do, how they feel about it, the people there, what they want from their career). Admin-editable name and description per area (Platform Settings or a small admin list; reuse an existing admin pattern), not editable checklists.
- **Area tags**: Memory Items and Life Threads get one or more area tags, set by the step that saves them (add the field to their model answer; untagged old rows stay untagged).
- **Table** `life_map_areas` (user, area, known summary, missing checklist points, updated at).
- **Life Map step at Conversation end**, after Memory Items and Life Threads: one model call, only for areas the Conversation touched (from the tags); writes Known and Missing per area. New prompt and model settings; step name in the Model Call Log.
- **Life Map Curiosities replace Fill a gap**: when none is waiting, code writes one for the area with the most Missing points (skipping topics the User asked to drop), Goal = the missing point(s), asked only when the User's message opens the topic, never in a Check-in (same delivery rules Fill a gap has today). Fill a gap is removed (code, prompt text, setting); existing Fill a gap Curiosities are left as they are.
- **Memories page**: shows the Life Map (Known per area) and Patterns, using existing components and today's design; **"What helps you" is removed**. The User Portrait and Memory Categories views are rethought with existing components so the page shows what matters (keep delete for every User Memory the User can see today). Update the design references in `web/design/reference/` with the new content so the pixel test checks the page.
- Delete My Data and Account Deletion remove the Life Map. A User can delete an area's summary (it is User Memory).

## Acceptance criteria

- [ ] A Conversation about work and a sister tags the new Memory Items and Life Threads with work and family, and the Life Map step writes Known and Missing for those two areas only (webhook test; model input shows only touched areas)
- [ ] With no Life Map Curiosity waiting, Conversation end writes one for the area with the most Missing points, with its Goal; Fill a gap is no longer written (webhook test)
- [ ] A Life Map Curiosity is never sent in a Check-in and is asked only when the User's message opens its topic (test)
- [ ] Memories page shows the Life Map and Patterns, without "What helps you"; Users can delete what they see (Vitest + `run-dashboard` at 1280px and 390px; pixel test passes)
- [ ] Delete My Data clears the Life Map (test)
- [ ] `/run`: two Conversations touching work and family; the database shows tags and both areas' Known/Missing; the next Conversation end writes a Life Map Curiosity
- [ ] All checks pass (paste output)

## Notes

- Code pointers: `core/post_conversation.py` (order of steps), `core/user_memory.py`, `core/life_threads.py`, `core/curiosities.py` (Fill a gap), `core/memory_categories.py`; web `app/(dashboard)/(user)/memories`.
- Issue 04 adds `purpose`/`target` to Curiosities; here just write the Life Map Curiosity with its area recorded in a way 04 can map (e.g. keep the area key on it).
- Docs: CONTEXT.md (Life Map, Memory Item, Life Thread, Curiosity: Fill a gap replaced), `docs/message-pipeline/README.md` (new Conversation-end step), `docs/developer/user-memory.md`.

## Comments
