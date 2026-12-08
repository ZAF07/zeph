# 09 — Act Stage Planner and Direct ask

Status: ready-for-agent
Track: B
Blocked by: 08

PRD: "Planners and the Reply Brief" (Act, Direct ask). GRILL: Q5, Q10. ADR-0044.

## What to build

Act steps and the Direct ask are planned by the Act Stage Planner.

- **Act Stage Planner:** its own prompt and model.
  - **Input:** the shared base, the Journey's state, the Change Plan, the stage's Admin-set Moves, and **practice Knowledge only, from published Knowledge (research-backed or established practice), never made up by the model.**
  - **Output:** like the other Stage Planners.
- **The Director can pick Act.** Steps (Choose a change, Pick a practice, Plan, Try and follow up, Review) exit through the Step Check. The Change Plan is kept as today, and marked part of life at Review.
- **Direct ask:** the Director spots it (Act Tier, not struggling) and picks Act. The Act Stage Planner makes the offer from the Admin-edited lines. Code turns the User's choice into the next Direction:
  - "look at why now" → Formulation at once, then Understand,
  - "another time" → Understand Journey Follow-up,
  - "hear a theory" → Share,
  - "practices now" → Act at Pick a practice.

  Other Tiers get Casual's usual reply, never an upsell.
- **Remove Act steps, the "start Act" lines and the Direct ask lines from the Casual Planner.**
- Add Eval cases (don't run them). Check whether understand-reflect-act issue 14 (Direct ask reliability) is now covered, and say so in Comments.
- **Change Plan evidence keeps its context** (issue 04, GRILL Q4a). The goal (from Choose a change) and each try (from Try and follow up) are stored with their exchange and note, in the same shape as step outcomes (`EvidenceContext`), including every try: today only the last try gets context, since earlier ones just move the step to the next agreed time.
  - Every call shown the goal or the tries (the Act Stage Planner, the Step Check, Follow-up writing) is shown quote + note + exchange, never the bare quote. Goals and tries kept before this show "no context".
  - Home still shows only their words: nothing changes for the User.
  - Needs a migration on `change_plans` (a context field for the goal, and context inside each try's JSON); check the newest migration number first.
  - The Follow-up message shows the goal twice today: with context (Choose a change's outcome, under earlier steps) and bare ("Their goal, in their words"). Keep one.

## Acceptance criteria

- [ ] Seam 1: the Director picks Act, and the planner gets only published practice Knowledge, with no Curiosities or Learning Aims.
- [ ] Seam 1: each Direct ask choice gives the right next Direction (4 tests); a non-Act Tier User gets no offer.
- [ ] A practice not in the Knowledge shown is refused (test).
- [ ] The Casual Planner's call no longer shows Act steps or Direct ask lines (test).
- [ ] `/run`: an Act Tier User asks for help; "practices now" leads to Pick a practice and a Change Plan.
- [ ] Each try kept at Conversation end saves its exchange and note, also tries before the last (Seam 1); Delete My Data and Account Deletion remove them (tests).
- [ ] The Act Stage Planner's and the Follow-up's calls show the goal and tries with their exchange and note; old ones show "no context" (test on what the scripted call received).

## Blocked by

- 08

## Notes from issue 04 (8 Dec 2026)

Evidence with context is built (archive/04-evidence-keeps-its-context.md). Reuse it; don't make a second shape:
- `EvidenceContext` (the exchange and the note) and `ExchangeMessage` in `core/models.py`. A step outcome keeps it in `journey_steps.outcome_context` (JSON, a copy, so it outlives Message Retention).
- `core/journey_evidence.py`: `evidence_context_for(messages, quote, note, size)` builds it from the Conversation (it finds the User's latest message holding the quote word for word, else gives None, so it doubles as the word-for-word check); `describe_evidence(label, quote, context)` writes it for a model, or marks it "no context"; `WITH_CONTEXT` is the shared heading phrase.
- The size is the Platform Setting `journey_evidence_context_messages` (6). The model gives the one-line note itself, as Journey judging's `note` does.

## Notes from issue 08 (8 Dec 2026)

Built for you to copy (archive/08-reflect-stage-planner.md):
- `core/reflect_planner.py` is the second Stage Planner. The reply path picks a planner by Direction in `ReplyService._stage_planners()`; add Act there.
- **Keeping the step:** don't write a new record. Take the step's terms from `journey_rules.step_terms_of` (agreed time come or to come, Check-in Pause, only if they raise it), show them with `journeys.step_notes`, and keep the step with `JourneySteering.record_taken`, as `ReflectStagePlanner.record_after_reply` does. Then woven Follow-ups, user-raised asks and lifted brush-off pauses keep working. To take Act steps off the Casual Planner, add Act to the Reflect check in `offered_step_of`.
- **Weekly cap** counts a Journey once per Conversation (`zeph_asks_this_week` with each step's Journey).
- **Step Check:** `StepCheck.check` routes a Reflect Journey to `_check_reflect`; add Act beside it. Allowed results per step are in `RESULTS_BY_STEP` (`core/step_check_rules.py`). Conversation-end judging now leaves reached and skipped steps alone.
- **Eval:** `core/evals/reflect_planner_eval.py` reuses the Understand eval's helpers; `understand_planner_eval.journey_at` builds a Journey of any stage at a step. The Reflect planner's model call is one shared function (`ask_reflect_stage_planner_model`) used by the reply path and the Eval; do the same for Act.
- `core/understand_planner.py` holds the shared Stage Planner parts for now (see issue 12's Comments).
