# 02 — Hurting vs Overwhelmed

Status: ready-for-agent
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

- [ ] The Understanding answers a level (none / hurting / overwhelmed), stored where struggling was; old rows still read correctly
- [ ] Every struggling rule now keys on Overwhelmed only (list them in Comments)
- [ ] Hurting mid-Journey: the Director still picks the stage and the Stage Planner moves the step (World test)
- [ ] Overwhelmed mid-Journey: Casual, Journey held; next calm message goes back to it (World test)
- [ ] Hurting keeps directness and named ideas; Overwhelmed drops them (tests)
- [ ] `overwhelmed` is a valid hold-back reason; a plan giving it while the level isn't Overwhelmed counts as invalid (test)
- [ ] Understanding Eval cases: calm-sounding fresh grief → Overwhelmed; painful but reflective → Hurting; sliding mid-chat (not run; ask the owner)
- [ ] Prompt migrations use `reload_prompt_unless_edited`; hand-merge steps for prod-edited prompts
- [ ] CONTEXT.md Hurting and Overwhelmed marked built; ADR-0049 status updated
- [ ] `/run`: a painful but reflective message gets an acknowledging reply that still moves forward; "I can't, this is too much" gets a reply that only stays with them; evidence in Comments
- [ ] `uv run ruff check .`, `uv run ruff format --check .`, `uv run mypy src` and the related `uv run pytest` tests pass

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
