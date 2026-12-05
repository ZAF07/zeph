# 03 — Life Map: what Zeph knows and what's missing, per life area

Status: in-progress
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
- [ ] A Life Map Curiosity is never sent in a Check-in and is asked only when the User's message opens its topic, or at a calm, natural pause (changed by the owner, 6 Dec 2026; see Comments) (test)
- [ ] Memories page shows the Life Map and Patterns, without "What helps you"; Users can delete what they see (Vitest + `run-dashboard` at 1280px and 390px; pixel test passes)
- [ ] Delete My Data clears the Life Map (test)
- [ ] `/run`: two Conversations touching work and family; the database shows tags and both areas' Known/Missing; the next Conversation end writes a Life Map Curiosity
- [ ] All checks pass (paste output)

## Notes

- Code pointers: `core/post_conversation.py` (order of steps), `core/user_memory.py`, `core/life_threads.py`, `core/curiosities.py` (Fill a gap), `core/memory_categories.py`; web `app/(dashboard)/(user)/memories`.
- Issue 04 adds `purpose`/`target` to Curiosities; here just write the Life Map Curiosity with its area recorded in a way 04 can map (e.g. keep the area key on it).
- Docs: CONTEXT.md (Life Map, Memory Item, Life Thread, Curiosity: Fill a gap replaced), `docs/message-pipeline/README.md` (new Conversation-end step), `docs/developer/user-memory.md`.

## Comments

### 6 Dec 2026 — decisions made while building (agent)

- **Admin-edited names:** a small "Life areas" list on the admin Memory Categories page (the issue allowed "a small admin list"). Table `life_areas` holds a row only for an area an Admin edited; the wording fixed in code is used otherwise. Checklists are fixed in code and shown read-only.
- **Checklists:** 3 or 4 points per area, written by the agent in `LIFE_AREA_CHECKLISTS` (`core/life_map.py`). Owner may want to polish the wording.
- **Missing is stored as the checklist points' text** (`life_map_areas.missing`, text[]). The model answers with point numbers and code maps them, so it can't invent a point.
- **Areas the User never talked about count, with their whole checklist Missing** (owner's decision, 6 Dec 2026: otherwise Zeph would never get to know that part of their life). The agent first built it for areas already on the Life Map only; changed.
- **A Life Map Curiosity may also be asked at a calm, natural pause, not only when the User's message opens the topic** (owner's decision, 6 Dec 2026, so Zeph can raise a part of life they never bring up). This changes the issue's "same delivery rules Fill a gap has today" and the third acceptance criterion's "asked only when the User's message opens its topic"; it fits GRILL D20 ("asked only at openings"). Still never in a Check-in, never mid-story, last in its group of the due list, and under every Curiosity rule (none while struggling, the Need's treatment, pace, backing off). Old Fill a gap ones keep their old rule.
- **One waiting Life Map Curiosity is kept up to date:** at each Conversation end its Goal is set to what its area misses now; it is closed once the area misses nothing. (Not in the issue; without it Zeph could ask what it just learned.)
- **Fill a gap:** code that writes it is removed. The aim value `fill_a_gap` stays readable, with the same delivery rules, because existing ones are left as they are. There was no Fill a gap Platform Setting; its constant (`FEW_ITEMS_FOR_A_GAP`) is gone.
- **Deleting a Memory Item or Life Thread also deletes the Life Map summary of each area it is tagged with** (and deleting all Memory Items deletes the whole Life Map), since the summary may repeat the deleted fact. Not in the issue; added for the User's privacy.
- **The area key is kept on the Curiosity** in `curiosities.life_area`, for issue 04 to map to purpose and target.
- **User Portrait does not read the Life Map yet** (PRD says "may"); left out to keep the change small.
- **Prod prompts (checked read-only, 6 Dec 2026):** `memory_processing_prompt`, `life_thread_keeping_prompt` and `reply_plan_prompt` all equal the seed, so migration 0139 reloads them (0138 before the rebase onto issue 01's migration); nothing to merge by hand.

### 6 Dec 2026 — code review (standards and spec, two reviewers) and what was done

Fixed:
- A Life Map answer without a list of missing points was saved as "nothing missing" (and would close the waiting Curiosity). Now that entry is skipped.
- A Memory Item Zeph removes at Conversation end ("forget that"), or moves out of an area, left the area's summary as it was. Now the area's entry is deleted and written again from what is left.
- An area the User asked to drop in the Conversation that just ended could get a new Life Map Curiosity at once (the dropped list was read before the reactions were saved). Now it is read after.
- Deleting a Memory Item or Life Thread and clearing its areas' summaries now happen in one transaction.
- Stale wording after the calm-pause change (docstrings, a constant's name); one helper for reading the life areas.

Left as they are, on purpose:
- `GET`/`DELETE /api/move-outcomes` stay in the backend (the issue says to leave Move Outcomes working; only the page section goes). A User can no longer delete one Move Outcome on the Dashboard, only all with Delete My Data. Owner's call if a delete is wanted back.
- "Asked at an opening or a calm pause" is the Reply Plan's judgment from prompt text, as Fill a gap's rule was; code only keeps it out of Check-ins and last in the list.
- A topic dropped through another kind of Curiosity doesn't block a life area (no target on those until issue 04).
- A Thread Zeph only brought up counts as touching its areas.
- The waiting limit can be passed by one for a while, as with Fill a gap before.
- A User who deletes an area's summary may later be asked about that area again (the area then counts as unknown). Deleting a summary is not "drop this topic".
- A User's delete that lands while the Life Map model call is running can be written back by that call (rare; the Portrait has a guard for this, the Life Map doesn't yet).
