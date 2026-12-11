# 02 — Hurting vs Overwhelmed

Status: completed
Type: feature
Track: A
Blocked by: conversation-director 22
Grill: Q4, Q9
PRD stories: 38–43

## Parent

`.scratch/moment-to-journey/PRD.md`

## What to build

Pain alone no longer makes Zeph go dull. The Understanding's single "struggling" yes/no becomes a level: none, **Hurting** or **Overwhelmed**.

- **Understanding.** Hurting: talking about something painful but able to think about it ("my daughter and my twin never gave back, I'm giving up on them"). Overwhelmed: flooded right now ("I can't stop crying, everything's falling apart", "this is too much"), panic, can't think, or a recent shock such as a death that morning, **even if they sound calm**. When unclear: Hurting. The prompt carries these examples plus borderline ones.
- **Every place that reads struggling today maps to Overwhelmed**, nothing else: the Director's no-call Casual and the Held Journey, listening-only Learning Aims, dropping a knowledge point that names an idea, no practices in Act, directness left out, no Check-in offered or woven in. Find them all (the pipeline README and a code search for struggling).
- **Hurting** gets none of those. The Casual and Stage Planner prompts say: acknowledge it in a line, then carry on (the Journey, a view, a gentle idea, usual directness). Example: "That's a lot to carry, giving that much and getting nothing back. Is it mostly them two, or has it happened with other people as well?"
- **Mid-chat changes.** Hurting → Overwhelmed switches at once (Journey held). A calm message after Overwhelmed picks back up (Held Journey, as today).
- **Issue 22's reason list** gains `overwhelmed` as a valid reason to hold back (code-checked against the Understanding's level).
- The Safeguard is unchanged.

## Acceptance criteria

- [x] The Understanding answers a level (none / hurting / overwhelmed), stored where struggling was; old rows still read correctly
- [x] Every struggling rule now keys on Overwhelmed only (list them in Comments)
- [x] Hurting mid-Journey: the Director still picks the stage and the Stage Planner moves the step (World test)
- [x] Overwhelmed mid-Journey: Casual, Journey held; next calm message goes back to it (World test)
- [x] Hurting keeps directness and named ideas; Overwhelmed drops them (tests)
- [x] `overwhelmed` is a valid hold-back reason; a plan giving it while the level isn't Overwhelmed counts as invalid (test)
- [x] Understanding Eval cases: calm-sounding fresh grief → Overwhelmed; painful but reflective → Hurting; sliding mid-chat (not run; ask the owner)
- [x] Prompt migrations use `reload_prompt_unless_edited`; hand-merge steps for prod-edited prompts
- [x] CONTEXT.md Hurting and Overwhelmed marked built; ADR-0049 status updated
- [x] `/run`: a painful but reflective message gets an acknowledging reply that still moves forward; "I can't, this is too much" gets a reply that only stays with them; evidence in Comments
- [x] `uv run ruff check .`, `uv run ruff format --check .`, `uv run mypy src` and the related `uv run pytest` tests pass

## Blocked by

- `.scratch/conversation-director/issues/22-stage-planner-not-now-hands-to-casual.md`

## Comments

### Plan (11 Dec 2026)

- `Distress` (none / hurting / overwhelmed) replaces `UnderstandingForm.struggling`; `form.overwhelmed` is what every old struggling rule reads. Saved in the same JSON form as `distress`; an old row or answer with `"struggling": true` reads as Overwhelmed (the old rule, so nothing old gets less careful).
- `UnderstandingShape.struggling` becomes `distress` (Model Call Log, Admin API, Dashboard trace shows "Distress").
- `NotNowReason.OVERWHELMED`; `plan_or_hold_back` treats it as no reason unless the Understanding is Overwhelmed (retry, then held back without a valid reason).
- Prompts: Understanding (level, examples, borderline), Director, Casual Planner, the three Stage Planners. One migration reloads them with `reload_prompt_unless_edited`.
- Eval: `distress` expectation replaces `struggling`; new cases; seed cases reloaded with `reload_eval_case_unless_edited`.

### Every struggling rule, now Overwhelmed only

All read `UnderstandingForm.overwhelmed` (True only for Overwhelmed):

1. Director's no-call Casual (`skip_reason`, `OVERWHELMED_REASON`) — `core/direction_rules.py`, `core/conversation_director.py`
2. Held Journey (`pick_held_journey_id(..., upset=overwhelmed or safeguard)`) — `core/conversation_director.py`
3. Directness line left out — `describe_directness` in `core/casual_planner.py`
4. No photo unless asked — `may_send_photo` in `core/casual_planner.py`
5. Knowledge point that names an idea dropped — `format_knowledge_for_reply` / `recall_point` in `core/knowledge_retrieval.py` (Casual and stage replies, `core/reply_service.py`)
6. No Curiosity raised or followed up — `CuriosityRaiser.due` in `core/curiosities.py`
7. No Check-in woven in or offered — `may_weave_check_in` in `core/woven_check_ins.py`
8. No Due Journey Check-in — `latest_is_overwhelmed` in `core/due_journey_check_ins.py`, `core/check_ins.py`
9. Prompts: listening-only Learning Aims, no Journey work while held, Curiosity reasons, named ideas only when not Overwhelmed (Casual Planner); no practice and no named idea (Stage Planners); Director's Opening and Held Journey lines.

Left as they were on purpose: the persona's tone lines ("be gentle when they're hurting", stickers "never when someone is struggling"), and the send-photo and sticker tool descriptions. They set the reply's tone, not whether Zeph holds back, and the reply model never sees the level. Owner follow-up: maybe reword the persona's "be gentle when they're hurting" so it can't pull Hurting replies soft (story 43).

### Evidence (11 Dec 2026)

- **Level stored where struggling was:** `Distress` on `UnderstandingForm.distress`, saved in `understandings.form` as `"distress"`. Old rows and answers with only `"struggling": true` read as Overwhelmed (`read_distress`); tests `test_an_old_answer_that_says_only_struggling_reads_as_overwhelmed`, `test_understanding_migrations` (an old stored form reads Overwhelmed).
- **Every struggling rule keys on Overwhelmed:** listed above; `grep -rn struggl src/companion --include=*.py` finds only the legacy readers.
- **Hurting mid-Journey (World test):** `test_hurting_mid_journey_keeps_the_stage_and_the_planner_moves_the_step`: the Director is asked and sees "Distress: Hurting", the stage holds, the plan leads with "Get curious".
- **Overwhelmed mid-Journey (World test):** `test_hurting_then_overwhelmed_holds_at_once_and_a_calm_message_goes_back`, plus the existing Held Journey tests.
- **Directness and named ideas:** `test_a_hurting_users_casual_planner_keeps_the_directness`, `test_a_point_naming_an_idea_reaches_the_reply_while_they_are_only_hurting`; the Overwhelmed versions drop both.
- **`overwhelmed` hold-back reason:** `test_overwhelmed_is_a_valid_hold_back_while_the_understanding_says_so`, `test_overwhelmed_twice_when_they_are_not_counts_as_no_valid_reason`, and the World test `test_overwhelmed_as_a_reason_while_only_hurting_is_no_valid_reason` (retried, then "held back without a valid reason").
- **Eval cases (not run):** `calm-fresh-grief-is-overwhelmed`, `painful-but-reflective-is-hurting`, `slides-from-hurting-to-overwhelmed`; five old cases now expect a level. Ask the owner before running: `make eval EVALS=understanding CASES=calm-fresh-grief-is-overwhelmed,painful-but-reflective-is-hurting,slides-from-hurting-to-overwhelmed` (costs money).
- **Migration:** 0178 (renumbered from 0176 after rebasing past issues 13 and 01) reloads six prompts with `reload_prompt_unless_edited` and five cases with `reload_eval_case_unless_edited`; 13 migration tests. Prod checked read-only (at 0175): Director, Casual, Reflect and Act prompts equal the old seeds and reload; Understanding (`0aac34ed…`) and Understand Stage Planner (`dd10b8fd…`) are your own, so hand-merge steps are in `docs/PROMPT_EDITS_AND_DEPLOYS_GUIDE.md` under "0178". Until the Understanding one is merged, prod keeps answering "struggling", read as Overwhelmed (as careful as today).
- **Docs:** CONTEXT.md Hurting and Overwhelmed marked built; ADR-0049 status updated; message-pipeline README, model-calls and check-ins docs updated.
- **/run (worktree stack, real models, load-test chat channel, Admin User with directness "direct"):**
  - "my daughter and my twin never gave back. all those years I helped them and nothing. I'm giving up on them honestly" → Understanding `distress: hurting`. The Casual Planner was given "How direct they want you to be with your Read: direct". Reply: "That's a long time to keep showing up for both of them and get nothing back. No wonder you're at the end of your rope." / "Honestly though, "giving up" sounds more like hurt than a decision. What happened with them this time?" (it acknowledges, then gives a view and asks a forward question).
  - "I can't. I can't stop crying, everything's falling apart. this is too much" → `distress: overwhelmed`, Direction Casual "They are overwhelmed: Casual, to listen." with no Director call, and no directness line. Reply: "Oh, hey. That's a lot to be carrying all at once. You don't have to do anything with it right now — no figuring out, no deciding anything about them." / "Just breathe with me a sec. Slow. In through your nose, out slower. That's all. I'm right here."
  - The Journey path was not replayed in the app (a fresh worktree database has no Formulation); the World tests above cover it with a scripted model.
- **Checks:** `ruff check`, `ruff format --check`, `mypy src` pass. Full `uv run pytest` after the rebase: 3552 passed, 1 file failed to load (`test_held_journey_rules.py`, an old import); after the fix that file passes (16 tests). After the second rebase (past issue 01): full `uv run pytest` 3612 passed in 11m26s. Dashboard: `pnpm typecheck`, `lint`, `format:check` pass; `pnpm test` 943 passed.

### Owner follow-ups

- **Dashboard reference:** the Model Call trace now shows "Distress: None/Hurting/Overwhelmed" instead of "Struggling: Yes/No". `web/design/reference/AdminModelCallTrace.html` still draws "Struggling", so its pixel test will differ by that one fact until you update the reference and rebuild its baseline (agents don't edit `reference/`).
- **Hand-merge** the Understanding and Understand Stage Planner prompts after deploy (guide section "0178").
- **Persona:** it still says "be gentle when they're hurting". You may want to reword it so Hurting replies don't go soft.
- **Eval run:** ask before running the three new cases.

## Completion

- Completed: 2026-12-11
- Commit: 31d89292 (merge "Merge moment-to-journey issue 02: Hurting vs Overwhelmed (the Understanding reads a level; only Overwhelmed holds Zeph back; overwhelmed is a checked hold-back reason)"); branch commits b6ab2d8c "Issue 02: the Understanding reads Hurting or Overwhelmed; only Overwhelmed holds Zeph back" through 2f1c852f
