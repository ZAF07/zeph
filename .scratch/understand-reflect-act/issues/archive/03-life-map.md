# 03 — Life Map: what Zeph knows and what's missing, per life area

Status: completed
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

- [x] A Conversation about work and a sister tags the new Memory Items and Life Threads with work and family, and the Life Map step writes Known and Missing for those two areas only (webhook test; model input shows only touched areas)
  - Tests (`tests/test_life_map.py`): `test_a_conversation_about_work_and_a_sister_tags_and_writes_those_two_areas` (tags stored, only `[work]` and `[family]` in the model input, a made-up `health` entry dropped, step runs right after Life Threads), `test_the_steps_that_save_memory_are_shown_the_life_areas_to_tag_with`, `test_a_conversation_that_touches_no_life_area_makes_no_life_map_call`.
  - `/run` (6 Dec 2026, worktree stack, real models): two texts about a nursing job and a sister Mei. Memory Items tagged `{work}`, `{work}`, `{family}`; Life Threads `{work}` and `{family}`; `life_map_areas` got exactly `family` and `work`; the Life Map call's input held the area keys `family work` only; Model Call Log step `life_map`: 1 call.
- [x] With no Life Map Curiosity waiting, Conversation end writes one for the area with the most Missing points, with its Goal; Fill a gap is no longer written (webhook test)
  - Tests: `test_a_conversation_end_writes_one_life_map_curiosity_for_the_biggest_gap` (one `life_map` Curiosity, area `partner`, Goal = its missing points, no `fill_a_gap` row), `test_an_area_they_never_talked_about_misses_its_whole_checklist`, `test_only_one_life_map_curiosity_waits_and_its_goal_follows_the_life_map`, `test_a_waiting_life_map_curiosity_is_closed_once_its_area_misses_nothing`, `test_an_area_they_asked_to_drop_gets_no_new_life_map_curiosity`; migration test `test_the_migration_leaves_fill_a_gap_curiosities_and_untagged_memory_as_they_are`.
  - `/run`: after the first Conversation, `curiosities` held `life_map | partner | waiting` with Goal "Whether they have a partner, or want one; Who their partner is…; How the relationship is going; What they want for it". After the User mentioned a boyfriend, its Goal narrowed to the 3 points still missing. No `fill_a_gap` row was written.
- [x] A Life Map Curiosity is never sent in a Check-in and is asked only when the User's message opens its topic, or at a calm, natural pause (changed by the owner, 6 Dec 2026; see Comments) (test)
  - Tests: `test_a_life_map_curiosity_is_never_due_for_a_check_in` (both the webhook one in `tests/test_life_map.py` and the pure one in `tests/test_due_curiosity_weight.py`), `test_the_reply_plan_may_ask_a_life_map_curiosity_at_an_opening_or_a_calm_pause` (the Reply Plan reads the rule and the prompt line).
  - `/run`: a real Check-in was decided (1 row in `check_ins`); its model input listed other due Curiosities ("nurse educator") and not the Life Map question; the Life Map Curiosity stayed `waiting`. The Reply Plan's due list showed it as `[3]` with "Ask it when their own latest message opens this topic, or at a calm, natural pause in the chat; never mid-story, and never when they are upset, busy or leaving."
  - Not seen live: Zeph actually asking it. Other saved questions ranked ahead, and the pace rule held it back one reply after another question. The rule is the Reply Plan's judgment from prompt text, as Fill a gap's was.
- [x] Memories page shows the Life Map and Patterns, without "What helps you"; Users can delete what they see (Vitest + `run-dashboard` at 1280px and 390px; pixel test passes)
  - Vitest: `web/src/components/Memories.test.tsx`, `LifeAreasManager.test.tsx`, `web/src/lib/memories.test.ts` (132 files, 906 tests pass).
  - Pixel test (helper agent, fixture server, a copy of `compare.cjs` that blocks `protect.clerk.com`): all 8 pass. `Memories` 0.05%, `Memories--tab-patterns` 0.06%, `Memories--tab-threads` 0.07%, `Memories--tab-facts` 0.15%, `Memories--tab-summaries` 0.45%, `Memories--tab-photos` 0.08%, `M-Memories` 0.04%, `M-Memories--tab-patterns` 0.04%; heights equal.
  - `run-dashboard` at 1280px and 390px, signed-in test Admin, data from real Conversations: tabs "Life map | Patterns | What's going on | Facts | Conversation Summaries | Photos" (no "What helps you"); the Portrait, then cards for Work and career, Family, Goals and ambitions with Known and "Updated 6 Dec"; "Zeph doesn't know much yet about: Partner, Friends, Health, Money, Home, Interests, Values."; the Patterns tab showed the Pattern "Never says no to extra shifts". Deleting the Goals card at 390px moved it into the unknown line and removed its row. On the rebased build, deleting the work fact on the Facts tab removed the Work summary and kept Money and Goals. Admin: `/admin/memory-categories` lists the 10 life areas with name, description and the read-only checklist. No page errors.
- [x] Delete My Data clears the Life Map (test)
  - Tests: `test_delete_my_data_clears_the_life_map`, `test_deleting_an_account_removes_the_life_map`, `test_deleting_a_memory_item_or_life_thread_deletes_its_areas_summaries`, `test_a_memory_item_removed_in_chat_has_its_area_written_again_from_nothing`, and `tests/test_data_deletion.py::test_delete_my_data_removes_every_kind_of_data_but_keeps_the_account` (now with a Life Map row).
  - `/run`: `DELETE /api/me/data` with the signed-in User's token gave 204; `GET /api/life-map` then showed 10 areas, 0 known; `life_map_areas`, `memory_items` and `curiosities` had 0 rows for them.
- [x] `/run`: two Conversations touching work and family; the database shows tags and both areas' Known/Missing; the next Conversation end writes a Life Map Curiosity
  - 6 Dec 2026, worktree stack with `CHAT_CHANNEL_ADAPTER=load_test` (sends go to the log), real models, fake chat linked by SQL, Conversation times moved back instead of waiting. Conversation 1 (night shifts, charge nurse Priya, sister Mei): tags and both areas written as above; work missing 3 points, family missing 3. Conversation 2 (never says no, wants to be a nurse educator, calls parents on Sundays): new items tagged `{work,goals}`, `{work}`, `{family}`; Known rewritten for work and family; work missing went 3 → 1, family 3 → 2; a new `goals` area appeared. The Life Map Curiosity (Partner) was written at the first Conversation end and kept up to date at the next ones.
  - Again after the code review fixes and the rebase, on a copy of the main stack's database migrated 0137 → 0140 (27 Memory Items and 14 Life Threads stayed untagged, existing Curiosities untouched, all three prompts reloaded, no "Kept the stored" warning): one Conversation about a bakery job and a student loan gave items tagged `{work}` and `{money,goals}`, a Thread `{work,money}`, Life Map rows for goals, money and work, and a Life Map Curiosity about Family.
- [x] All checks pass (paste output)
  - On the rebased branch, 6 Dec 2026: `uv run pytest` → `2584 passed in 269.41s`; `uv run ruff check` → `All checks passed!`; `uv run ruff format --check` → `1110 files already formatted`; `uv run mypy src` → `Success: no issues found in 301 source files`; `pnpm lint` → no findings; `pnpm format:check` → `All matched files use Prettier code style!`; `pnpm typecheck` → no errors; `pnpm test` → `Test Files 132 passed (132)`, `Tests 906 passed (906)`.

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

## Completion

- Completed: 2026-12-06
- Commit: merged to `main` by fast-forward on 6 Dec 2026. Code: `830d2a86` (backend), `1b66bf82` (docs), `73dea0d0` (areas never talked about count), `7bb645ac` (calm pause), `d9904f02` (Dashboard), `4bff5547` (code review fixes), `ea9dbaa4` (test list), `52f0dcf6` (migrations renumbered to 0139 and 0140). Close-out: `d9a0eba4` (evidence, criteria ticked, issue archived).
