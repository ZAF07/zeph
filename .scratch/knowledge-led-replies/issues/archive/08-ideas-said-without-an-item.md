# 08 — Ideas said without an item: the Fit Check misses, the planner doesn't name

Status: completed
Type: improvement
Track: either
Found by: 05 (replay, 11–12 Dec 2026)

## What the replay showed

Issue 05's criterion "a Knowledge Item used in most Journey replies" was not met by any model pair. Plans named an item in 2 of 6 turns, yet 3–4 of 6 replies said an idea's substance. Two causes:

1. **The Fit Check misses the item on the 13:11 text.** "I'm still inconclusive on whether I am right or wrong… if you can help then great" got Beginner's mind / Decentering / The golden mean (Haiku / Sonnet) and Beginner's mind / Assent (Sonnet / Sonnet with 0189), never Dichotomy of control. Yet every planner answered with Dichotomy's substance ("whether Aly reaches out isn't yours to decide; how much you put in is"), from its own knowledge. Fit Check: deepseek-v4.1-flash, thinking off.
2. **The planner says an idea it was shown but doesn't choose it.** Sonnet / Sonnet turn 5: the Fit Check listed Dichotomy of control, and the aim used it, but `knowledge` and `knowledge_point` were empty.

Why it matters: code's point rules (nothing from the possible reason's own item before Share's yes, nothing while Overwhelmed, `point_names_idea`) read only `knowledge` / `knowledge_point`, so an idea carried in the aim slips past them. Also the Dashboard and the prod count show such a reply as using no knowledge.

Tried in 05 and dropped: a prompt line ("never carry an idea only in step_aim", migration 0189). In one Sonnet / Sonnet re-run it didn't change turn 5; the owner chose to drop it (12 Dec 2026).

## Ideas to weigh (not decided)

- Fit Check: try thinking on, or a stronger model, on the 13:11 text with the Knowledge Fit Check Eval (costs money: ask first).
- Planner: a code check that the aim and the point agree, or ask the planner once more when the aim offers a view but no item is chosen.

## Acceptance criteria

- [x] Decided with the owner which cause to fix first
- [ ] Re-measured with issue 05's replay and `scripts/measure_knowledge_led_replies.py`

## Comments

### 12 Dec 2026, prod after deploy (read-only, times in each User's own zone)

Backend restarted 00:59 SGT 12 Dec (16:59 UTC 11 Dec), prod at 0188. Checked up to ~12:35 SGT.

- **Knowledge used in 2 of 20 plans.** Stage Plans 1 of 14 (zaf 01:03, validate). Casual Plans 1 of 6 (zaf 12:26, Dichotomy of control). Baseline before deploy: 1 of 49.
- **Fit Check is not the main gap on prod.** It ran 19 times and offered items on ~11. Only Admins' answers are kept, so the rest are read from `model_calls.tokens_out`: 6 = `{"fits": []}`, 7 = 1 item, 10 = 2, 13 = 3 (zaf's 8 kept answers match this).
- **Cause 2 dominates: the planner drops what it is shown.** Drey (Asia/Kuala_Lumpur, explore): items offered on 5 replies, 10:11–10:21; `knowledge` was `[]` on all 10 Drey plans.
- **Clearest case, Drey 10:21:** "I'd like to hear what YOU have to say about the starting part". The Fit Check offered 2 items; the plan's `step_aim` gave its own view ("the start is where a task has the least shape… things with a clear step and a finish line get done") with `knowledge: []`.
- **Side note, not checked:** the reply sent after 10:21 was "I do have thoughts on why starting is so hard for you, and I also have things you can try today. Which do you want first?", not the plan's aim. One `act_stage_planner` call around then suggests the Direct ask path took over.
- The no-two-questions rule now fires: Drey 2 of 10 replies came right after a question (zaf's week before the deploy: 13 of 31).

Queries: `scripts/measure_knowledge_led_replies.py --since 2026-12-11`, plus ad hoc selects on `stage_plans`, `casual_plans` and `model_calls` from the deploy time.

### 12 Dec 2026, diagnosis: why the planner drops offered items (times Asia/Singapore)

Repro: the owner's own Casual Planner calls on prod, 12:24–12:35 SGT (Admin, so the full prompt, message and answer are kept). The Fit Check offered 2–3 items on 5 of 6 messages; the planner chose one once (12:26, Dichotomy of control, after "what else?"). Clearest misses: 12:32 "They listened… nothing changed" (Dichotomy of control offered first, not chosen) and 12:35 (Keeping score and Three kinds of friendship offered, not chosen).

Loop: replay the stored 12:35 call to Sonnet 5.5 as prod sent it, 5 runs, count runs with `knowledge` set (script kept outside the repo; ~22 s per batch, ~$5 spent in all on this diagnosis, owner-approved).

| Change to the stored prompt (one at a time) | Runs that chose an item |
|---|---|
| none (as prod) | 0 / 5 |
| drop "Your Read comes first… second point → choose none" | 0 / 5 |
| move the 3 items (38k chars, mid-message) to just before "Latest message:" | 0 / 5 |
| drop the strict fit rule ("only when When it fits matches… when none fits, use null") | 0 / 5 |
| decide knowledge right after `read`, before `guidance` (docs and output order) | 1 / 5 |

What the planner's own thinking shows (all 5 prod calls): it reasons about where_we_are, the learning aim, the promised topic and the Moves, then settles `guidance`. It never weighs the knowledge entries (12:35 only: "I'm skipping any extra background on friendship"). Knowledge is decision 23 of ~28 in the prompt, after `guidance`, and the Final decision check pushes toward less ("Would a simpler response work better?", "prefer the natural response").

Not the cause: wording of the knowledge rules, where the items sit in the message. Likely cause: nothing makes the planner decide about the items; null is the silent default. Unlike Curiosities (`no_curiosity_why`) and Openings ("ask one, or say why not"), knowledge has no "use it, or say why not" field.

Next to test (needs more spend; ask first): (a) a required `no_knowledge_why` when items were offered and none chosen, (b) (a) plus deciding knowledge before `guidance`, (c) a second case, 12:32, so one moment doesn't decide it. Same loop, 5 runs each.

### 13 Dec 2026: closed by journey-manager issue 04

- **Decided** in the journey-manager grill (Q5, ADR-0051): fix cause 2 in code. An Understand plan whose Move explains must name a knowledge item; one with none is asked once more, then a missing-knowledge note and one web search, then a reply that explains nothing. Built in journey-manager issue 04 (`core/knowledge_rule.py`).
- **Cause 1 (the Fit Check misses an item)** is not fixed here. When it misses, the rule now logs a missing-knowledge note instead of letting the planner explain from its own knowledge.
- **Re-measuring** is not done under this issue: it moved to journey-manager issue 07 (replay and prod counts), which counts `knowledge_rule` on Stage Plans. The second box stays unticked for that reason.
- Casual replies are outside the rule (Casual keeps its own planner).

## Completion

- Completed: 2026-12-13 (closed as replaced by journey-manager issue 04; see its archived file for evidence)
- Commit: 158e5861 (merge into main; branch commits a23cf01c, f7026d87, 2fddc181, 5d8a9d32)
