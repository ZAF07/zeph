# 08 — Ideas said without an item: the Fit Check misses, the planner doesn't name

Status: needs-triage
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

- [ ] Decided with the owner which cause to fix first
- [ ] Re-measured with issue 05's replay and `scripts/measure_knowledge_led_replies.py`

## Comments
