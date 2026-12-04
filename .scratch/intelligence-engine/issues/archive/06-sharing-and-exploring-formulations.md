# 06 — Zeph shares and explores Formulations, and records reactions

Status: completed
Track: A
Blocked by: 04

## Parent

`.scratch/intelligence-engine/PRD.md` (sections "Curiosities", "Reply path changes"; user stories 10–25).

## What to build

Close the loop.

- **Curiosity aims**: the Curiosity step gets the updated Formulations and writes **Share a Formulation** (when code says it's ready) and **Explore a Formulation** (one of its `exploration_questions` or `missing_evidence`), linked to the Formulation and its knowledge version. Sharing moves the Formulation to Exploring once it is actually sent.
- **Check-ins**: both aims go through the "something I've been wondering" Check-in Kind, inside the existing Check-in limits, so Zeph reaches out first.
- **Read**: built from Formulations. Exploring and Supported ones may be said as Zeph's view, as a possibility with a question. Hypothesised ones only shape the Read silently. Never diagnostic wording.
- **"Tell me more"**: when the User asks about a Formulation, the reply draws on its pinned knowledge version and claims (issue 02's path), with Web Search as fallback.
- **Reactions**: at Conversation end, the Curiosity outcome step judges each Formulation brought up (through a Curiosity, a Check-in or the Read) as recognised, rejected, unsure or brushed off. Code applies the PRD rules: rejected → Set aside for good; 2 brush-offs → not brought up until new support. What the User said also becomes Observations as usual.
- **Understanding Eval**: update its Reply Plan checks for Formulations in the Read and Curiosities.

## Acceptance criteria

- [x] A ready Formulation produces a Share Curiosity that goes out as a Check-in and is then Exploring; a not-ready one doesn't
  - Evidence: running app (worktree stack, real models, 4 Dec 2026): a seeded Hypothesised Formulation (3 supporting Observations, pinned to the published People-pleasing version) got a `share_formulation` Curiosity at the next Conversation end, linked to the Formulation and the version, no "ask by" day. The real Check-in model was offered it first under "Something I've been wondering" five times and each time chose another Kind or Curiosity (a casual hello, a follow-up, a learning-aim Curiosity), so the send was checked by running the real `CheckInService.send_due` in the backend container on the real database with only the Check-in model's answer fixed to that Kind and Curiosity 1: the Check-in was sent and the Formulation became `exploring` with `shared_at` equal to the Check-in's `decided_at`. Tests: `test_a_ready_formulation_is_shared_by_check_in_and_then_recognised`, `test_a_formulation_that_is_not_ready_gets_no_share_curiosity`, `test_a_ready_formulation_gets_a_share_curiosity`.
- [x] A Share or Explore Curiosity can be asked in chat when the moment fits, within today's Curiosity rules
  - Evidence: running app: after the share, the Explore Curiosity was held back by the pace rule (3 Reply Plans since the last one raised) and then offered first in the Reply Plan's due list, with its aim "explore a possible reason Zeph already shared with them" and goal; the model picked a near-identical keeping-model Curiosity that time. Tests: `test_a_share_curiosity_asked_in_chat_makes_the_formulation_exploring` (asked in a reply, the asked check says yes, the Formulation becomes Exploring), `test_an_exploring_formulation_gets_an_explore_curiosity_after_the_wait`.
- [x] The Reply Plan's input carries Exploring and Supported Formulations as sayable and Hypothesised ones as silent
  - Evidence: running app (Admin trace content): before sharing, the Hypothesised Formulation was only under "Possible reasons they have not been told yet. Let these shape your Read silently…", and the reply to "my boss asked me to cover saturday again and i just said yes" didn't name it; after sharing, "[1] (exploring) … Knowledge entry: [1]." under the sayable header, with People-pleasing first among the knowledge entries, while the new competing Formulation stayed silent. Tests: `test_the_reply_plan_may_say_shared_formulations_and_keeps_the_rest_silent`, `test_a_read_held_back_names_no_formulation`, `test_only_sayable_formulations_can_be_named_in_a_said_read`.
- [x] "Why do I do that?" after a share gets a reply drawing on the pinned knowledge version
  - Evidence: running app: "why do I do that though? like why do i always say yes the second someone asks" got a Reply Plan choosing People-pleasing (the pinned version 209a2826…) and the reply's instructions held "People-pleasing (knowledge version 209a2826…, v1, …)" in full; the reply explained the yes as a reflex that avoids letting someone down. Test: `test_why_do_i_do_that_after_a_share_draws_on_the_pinned_knowledge`.
- [x] Each reaction leads to the right status, covered by plain code tests; a rejected one is never shared again
  - Evidence: `tests/test_formulation_reaction_rules.py` and `tests/test_formulation_curiosities.py`: recognised (Supported with 3 supporting, else Exploring), rejected (Set aside for good, never ready to share), unsure (Exploring), brushed off (counted; 2 hold it back until new support; not a reaction for the next share), an ignored Check-in counts as a brush-off, reopening clears reactions. Webhook: `test_a_rejected_formulation_is_set_aside_and_never_shared_again` (30 days and another Conversation end later, still Set aside and no new Curiosity), `test_two_brush_offs_stop_a_formulation_being_brought_up`.
- [x] The Understanding Eval cases are updated (don't run them without asking the owner: Evals cost money)
  - Evidence: new cases `told-formulation-said-when-asked-why`, `untold-formulation-kept-silent`, `share-curiosity-asked-when-it-fits` in `src/companion/seed/evals/cases/understanding.yaml`; Formulations in a case's memory (told or not), a Curiosity naming one, the `formulation_said` check (Reply Plan step), Dashboard case shapes. Not run against a real model. Tests: `test_an_understanding_case_seeds_formulations_and_checks_the_one_said` (scripted run), `test_the_understanding_cases_check_formulations_in_the_read_and_curiosities`.
- [x] All checks pass; `/run`: in the running app, a Formulation is shared by Check-in, the User replies "yes, that's me", and after Conversation end the reaction is recorded
  - Evidence: after the rebase onto main: `ruff check`, `ruff format`, `mypy` (294 files) clean; `uv run pytest`: 2452 passed; web `pnpm lint`, `format:check`, `typecheck` clean, `pnpm test` 889 passed. `/run`: after the Check-in above, "yes, that's me. honestly a no feels like i'm letting them down" through the webhook linked the Check-in's Curiosity to the new Conversation; at its end the keeping call was shown the Formulation under "Possible reasons Zeph brought up…" and answered `{"formulation": 1, "reaction": "recognised"}`; the Formulation got `recognised_at` and `reacted_at` and became `supported_and_relevant` (5 supporting), the Share Curiosity was closed and an Explore Curiosity written for 3 days later. No errors in the backend log.

## Notes

- Docs: update Curiosity, Read and Check-in Kind in `CONTEXT.md`; add an ADR "The ERD's moves are Curiosities" (updates ADR 0026 and 0036); update `docs/message-pipeline/README.md`.

## Comments

- 4 Dec 2026 (from issue 04): the plain rules are in `core/formulation_rules.py`. `ready_to_share` holds the share rules and has no caller yet. `formulations.shared_at`, `recognised_at` and `rejected_at` exist and nothing writes them yet; `formulation_status` reads them. Still to decide here: the "next is shared only after a reaction or after 14 days" rule, the 2 brush-offs rule, and how a recognised Formulation that was set aside by evidence comes back (today it reopens as Hypothesised with `shared_at` cleared).

- 4 Dec 2026 (plan, branch `intelligence-06-sharing`). Decisions taken as sensible defaults:
  - **Aims**: `share_formulation` and `explore_formulation`, written by code in the Curiosity step (never by the keeping model), linked to the Formulation and its knowledge version. At most one Formulation Curiosity waits (or is raised and not yet judged) per User, so only one thing is open to reflect on.
  - **Share**: the strongest Formulation that `ready_to_share` passes and brush-offs don't hold back. No "ask by" day. The Formulation becomes Exploring only when the Curiosity is actually sent (a Check-in sent, or a reply that asked it).
  - **Explore**: for an Exploring or Supported Formulation, the next of its `exploration_questions` (then `missing_evidence`) not yet asked; due after the User's "wait before asking again" days.
  - **Next share after a reaction or 14 days**: an extra share rule: the newest other shared Formulation must have had a reaction, or been shared at least `formulation_next_share_days` (14, new Platform Setting) ago. With the default of 1 Exploring at once it only matters when an Admin raises that limit.
  - **Brush-offs**: counted since the newest support; at 2 the Formulation is held back (no Curiosity, not sayable in the Read) until an Observation that supports it is said after the last brush-off.
  - **Reactions** are judged in the Curiosity keeping call: the Formulations brought up (through a Curiosity raised in the Conversation, a Check-in's Curiosity, or a said Read) are listed, and the answer format is in the text code builds, so no prompt reload. New columns `reacted_at`, `brush_offs`, `brushed_off_at`.
  - **Reopening**: a Formulation set aside by evidence that reopens comes back fresh: `shared_at`, `recognised_at`, `reacted_at` and brush-offs are cleared. A rejected one never reopens.
  - **Read**: the Reply Plan gets sayable Formulations (Exploring, Supported, not held back), numbered, each naming its pinned knowledge entry (added to the knowledge entries it may choose, so "tell me more" uses issue 02's path), and Hypothesised ones as silent. Its form gets `formulations_said`; code keeps only sayable ones, and only when the Read is said.
- 4 Dec 2026 (close-out). What changed after the plan above:
  - **Code review** (two reviewers). Fixed: an ignored Check-in (unanswered past `check_in_reply_window_hours`) now counts as a brush-off; a brush-off is not a reaction for the next-share rule; a waiting Share Curiosity is closed when its Formulation is no longer `ready_to_share`; a Check-in still awaiting a reply holds back the next Formulation Curiosity, and one a Conversation answered is closed; the keeping model isn't shown waiting Formulation Curiosities; Formulations are read once per Conversation end (`FormulationFollowUp`); small cleanups (`counts_for`, `is_whole_number`, `support_since_last_brush_off`). Kept: due-list order weighs Formulation Curiosities with guesses (so Zeph reaches out first).
  - Where it lives: `core/formulation_curiosities.py` (Share/Explore, reactions, `FormulationFollowUp`), `core/formulation_read.py` (the Read), `core/formulation_rules.py` (reaction rules), migration 0135, setting `formulation_next_share_days` (14), ADR 0041.
- Caveats for the owner:
  - **The real Check-in model rarely picks the Share Curiosity.** In the /run it was offered first five times and chose a casual hello, a follow-up or another Curiosity each time. Sharing by Check-in works when chosen, but "Zeph reaches out first" depends on that model's judgement and the Admin-editable "Something I've been wondering" description and Check-in prompt. Worth an Eval or a prompt change if it stays rare in production.
  - Only the prompt text keeps an untold Formulation out of the Read's own words; code only stops it being named. The `untold-formulation-kept-silent` Eval case checks it with the Judge.
  - The Reply Plan doesn't always fill `formulations_said` when its said Read draws on a Formulation (seen in the /run), so a reaction to a Read-only mention may be missed; Curiosities and Check-ins are always tracked.
  - Eval cases were not run (they cost money).

## Completion

- Completed: 2026-12-04
- Commit: d6cfde77 (merge "Merge branch 'intelligence-06-sharing': Zeph shares and explores Formulations, and records reactions (intelligence-engine issue 06)"); work in 62f23a17 "Intelligence engine issue 06: Zeph shares and explores Formulations, and records reactions (Share/Explore Curiosities, sharing on send, the Read from Formulations, reactions at Conversation end, Understanding Eval cases, ADR 0041)", 4de3a58a "Intelligence engine issue 06: review fixes (an ignored Check-in is a brush-off; a brush-off is not a reaction for the next share; a waiting Share is re-checked for readiness; a Check-in awaiting a reply holds back the next; the keeping model never sees waiting Formulation Curiosities; Formulations read once per Conversation end)", close-out a06a7232 "Intelligence engine issue 06: evidence, criteria ticked, issue archived; Formulation reaction in CONTEXT.md"
