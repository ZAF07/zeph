# 04 — Explaining replies need a knowledge item

Status: completed
Type: feature
Track: B
Blocked by: —
Grill: Q5
PRD stories: 23, 25–31
Closes: knowledge-led-replies issue 08

## Parent

`.scratch/journey-manager/PRD.md`

## What to build

Code only. Prompt lines for this land in 05 (Track A owns the planner prompt).

- **Moves get an "explains" flag** (Admin-editable, like "asks a question"). Migration sets it on Reframe, Offer a perspective and Push; 05 adds the new Moves with it.
- **The rule, on Understand Stage Plans:** a plan whose lead or supporting Move explains, and that chose no knowledge item (or one it wasn't shown), is refused and asked once more, told why.
- **Still none:** code writes a gap note (`gap_notes`, the existing shape) and calls the existing web search port (Tavily) once with the plan's topic, within the User's daily web search limit. A usable result is given to the planner for that reply only, as a source to think with; its URL is kept on the Stage Plan. The reply never says it searched.
- **Still nothing usable** (no result, limit used up, Web Search off): the plan falls back to its Ask or an acknowledgement with no explanation (no explaining Move).
- Log each outcome on the Stage Plan (`knowledge_rule`: ok / retried / web / fallback) so 07 can count it.

## Acceptance criteria

- [x] An explaining plan with no item is asked again; the second plan with an item is used (World test)
- [x] Still none: a gap note is written and web search is called; the result reaches the planner and the URL is kept (World test)
- [x] Limit used up or no result: no explaining Move in the reply, gap note still written (World test)
- [x] A plan with an asking Move and no item passes (World test)
- [x] Migration sets the flag; an Admin's edited Move is kept
- [x] `/run`: a message on a topic with no item ends in web or fallback, shown in the Model Call Log and the Stage Plan

## Comments

### 13 Dec 2026: decisions (where the issue left room, or differs from the grill)

- **The plan's topic.** The form has no topic today and this issue may not touch the planner prompt. The "asked once more" note (code text, like the question rule's note) asks the planner for a short `topic` when no item fits. Code searches with it; when the plan gave none it uses what the Understanding says they mean. The first plan never has a topic; 05's prompt lines can ask for it up front. `topic` is kept on the Stage Plan.
- **The gap note** is a `gap_notes` row of a new kind, `missing_knowledge`: the topic as the gap, the User's latest text as the quote, the exchange as context. `CONTEXT.md` kept "Gap note" (the User's words filling a Journey gap) apart from knowledge gaps, so these rows are left out of everything a model reads as Gap notes (`describe_gap_notes_for`, the one place all five readers go through). They are for the knowledge pipeline and for 07's count.
- **Fallback wording** (beyond the grill's "asks for context or acknowledges", found in the live run): the code-written aim also says to give no explanation from the model's own knowledge and, if they asked for one, to say plainly Zeph has no good answer yet. Without it the reply model explained anyway when the User wrote "explain it properly". The Brief also leaves out the possible reason on a fallback.
- **Ask or acknowledge:** the fallback asks one open question for context, unless the last reply on the Journey asked one; then it only acknowledges and the Brief says to ask nothing.
- **What counts as "web":** only a third plan that explains from the source. A third plan that now chose an item is logged `retried`; one that explains nothing, or can't be used, becomes the fallback.
- **Exempt:** the reply that shares the possible reason after their yes at Share (issue 01's `shares_reason`). It is built on the Formulation's own item, and a fallback there would mark it shared without saying it.
- **Not the rule's job:** plans written by code (the Aware summary, the drift ask, the plain aim after a failed call) have no `knowledge_rule`.
- **For 05:** new Moves that explain (Explain, Challenge) need `explains: true` in `seed/moves.yaml` and in their migration. The planner prompt should say: choose an item when a Move explains, and give `topic` when none fits.
- **For 07:** count `stage_plans.form->>'knowledge_rule'`; missing-knowledge notes are `gap_notes.kind = 'missing_knowledge'`.

### 13 Dec 2026: run evidence (worktree stack, real model, times UTC)

Setup: worktree stack with the chat channel logging instead of sending; `make db-copy` (the local main database, at 0135, one Admin User, no Journeys); a shared Formulation with its Understand Journey and a Telegram link added with SQL. Every model setting was already DeepSeek v4.1 Flash; Tavily was the real one. Messages posted to `/telegram/webhook`.

| Sent | What happened | `knowledge_rule` |
|---|---|---|
| 05:27 "can you explain how being a middle child makes someone like that?" | One planner call, Offer a perspective with an item | ok |
| 05:28 "what is the fawn response…?" | One planner call, two items chosen | ok |
| 05:29 "how does bad sleep change how people handle friends? explain" | First plan explained with no item; asked once more; second plan chose an item | retried |
| 05:30 (Knowledge switched off for the User, so no item could fit) "why does a group chat going silent feel worse…? explain" | Three planner calls. Gap note: kind `missing_knowledge`, gap "why silence from a whole group lands harder than silence from one person…", their message as the quote, 6 messages of context. One Tavily search (`daily_usage.web_search_count` 0 → 1). Plan kept `web_source_url` (a page on pluralistic ignorance). The reply explained it and never mentioned a search or the source | web |
| 05:32 (web search count set to the limit) "why do I replay it for hours? explain" | Two planner calls, a second gap note, no search, plan rewritten: no Move, code-written aim | fallback |
| 05:37 and 05:43, after the fixes below | 05:37 (the reply before had asked): "I don't have a good answer for why yet — that one I'd be making up.", no question. 05:43: acknowledged, said it has no good answer yet, asked one open question; the reply's instructions held no possible reason | fallback |

Found in the run and fixed: the acknowledge-only fallback still asked a question (now the Brief says to ask nothing); the reply said "I'm not going to explain at you" and, on a later turn, explained anyway (aim reworded, see decisions).

**Model Call Log** (Dashboard, signed in as an Admin with Playwright): the trace of the 05:30 turn shows "Knowledge rule: Web source" on its newest planner call; the 05:32 trace shows "Knowledge rule: Explained nothing".

**Moves page:** "Explains" shows under "Asks a question", ticked on Reframe, Push and Offer a perspective only. Ticking it on Mirror and saving stored `explains = true`.

**Migration on existing rows:** on the copied database the flag came out on for exactly those three Moves. Then, with the column dropped and the version set back, Reframe's "how to do it" edited and Push renamed to "Nudge": after the migration ran again Reframe kept the edited text with the flag on, and "Nudge" was left off (an Admin ticks it).

**Prod check (read-only, 13 Dec 2026 13:40 SGT, Asia/Singapore):** prod is at 0188 and has Reframe, Push and Offer a perspective under those names; `understand_stage_moves` is Get curious, Mirror, Reframe, Offer a perspective. So the migration flags all three; nothing to do by hand. Deploy note in `docs/PROMPT_EDITS_AND_DEPLOYS_GUIDE.md` (0191).

**After the rebase onto issue 01** (Understand states, the Journey check; migration renumbered 0190 → 0191): fresh `make db-copy`, so 0190 then 0191 ran (the three Moves flagged). `journey_check_model` set to DeepSeek Flash in the worktree only (the owner asked for no Sonnet calls in this run). 05:59 "why does a group chat going silent feel worse…? explain": Director → Journey check → three planner calls → reply; gap note kept, one search counted, `web_source_url` kept, `knowledge_rule` web on the plan (state Explore it together) and on the newest planner call. 06:00, limit used up, "why do I feel physically cold when they ignore me? explain": two planner calls, second gap note, `fallback`; the reply: "I don't have a good answer for that yet. Any reason I gave you … would be me guessing", then one open question.

### 13 Dec 2026: code review

- Standards: no hard violations. Fixed: clearer names (`is_usable_when_asked_again`, `first_usable_result`, `_log_gap_and_search_web`), one duplicated line, a test mock, a private helper's name; dropped an assert on a starting value.
- Spec: fixed three findings: the fallback Brief still carried the possible reason from Explore it together on; a third plan that didn't explain from the source was logged `web`; the logged "asked a question" could differ from the final plan.
- Left as it is: a gap note with an empty topic is still written when both the plan and the Understanding give none (it still holds their message).

## Completion

- Completed: 2026-12-13
- Evidence per criterion:
  - Asked again, second plan used: `tests/test_understand_knowledge_rule.py::test_an_explaining_plan_with_no_item_is_asked_again_and_the_second_is_used`; live "retried" turn (Comments).
  - Gap note, web search, result to the planner, URL kept: `test_still_no_item_writes_a_gap_note_and_plans_from_one_web_source` (also: the search is counted, and the note stays out of Conversation-end inputs); live "web" turn.
  - Limit used up or no result: `test_with_nothing_usable_from_the_web_the_reply_explains_nothing` (both cases), `test_right_after_a_question_the_reply_only_acknowledges`; live "fallback" turns.
  - Asking Move with no item passes: `test_an_asking_plan_with_no_item_passes`; live "ok" turns.
  - Migration sets the flag, Admin's edit kept: migration 0191 on the copied database and the edited/renamed re-run (Comments); the Admin API and the Moves page save the flag (`tests/test_admin_moves.py`, `web/src/components/MovesManager.test.tsx`).
  - `/run`: web and fallback turns shown on the Stage Plan (`stage_plans.form`) and on the Model Call Log's card (Comments).
- Docs: `docs/message-pipeline/README.md` (4c), `CONTEXT.md` (Move, Gap note), ADR-0051 status line, `docs/PROMPT_EDITS_AND_DEPLOYS_GUIDE.md` (0191).
- Checks: ruff, ruff format and mypy pass; full backend suite 3778 passed (9m34s) after the rebase; Dashboard lint, format, typecheck pass and 950 tests pass.
- Commit: 158e5861 (merge into main; branch commits a23cf01c, f7026d87, 2fddc181, 5d8a9d32)
