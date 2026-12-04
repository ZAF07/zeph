# 07 — Observation and Formulation Evals

Status: completed
Track: B
Blocked by: 04, 05

## Parent

`.scratch/intelligence-engine/PRD.md` (section "Testing Decisions"; user story 35).

## What to build

Two lean Evals, built the way existing Evals are (ADR 0013, 0014), running the real step alone against the Eval database:

- **Observation Eval**: a made-up ended Conversation → checks by code that the right messages give Observations of the right type, with exact quotes, and small talk gives none. No Judge.
- **Formulation Eval**: a made-up User with Observations, a Pattern and the seed knowledge → checks by code which knowledge entry was linked (or none), and has the Judge check the evidence assessment, that a competing explanation was considered, and that there's no diagnostic wording.

About 3 starting cases each, including one where no knowledge fits.

## Acceptance criteria

- [x] Both Evals appear on the Eval Dashboard, with cases that can be added and edited like other Evals
- [x] The starting cases are seeded into the Eval database
- [x] Unit tests cover each case shape's checks with a scripted model
- [x] All checks pass; `/run`: one Eval Run of each in the running app, **only after the owner agrees** (it costs money)

## Notes

- Keep them lean: no extra scoring beyond what is listed.
- Docs: add both to the Eval entry in `CONTEXT.md`.

## Comments

- 4 Dec 2026 (implementation, branch `intelligence-07-evals`). Decisions made while building:
  - **Where it lives**: `core/evals/observation_eval.py`, `core/evals/formulation_eval.py`, shared helpers in `core/evals/step_alone.py` (save a made-up Conversation, read a step's latest logged call). `EvalCompanion.keep_observations()` and `keep_formulations()` run each real step alone, built as the app builds it, in its own Conversation-end trace.
  - **Observation case shape**: `messages`, each `{who, expect, text}`; `expect` is an Observation type or `none`. A Zeph line that expects one, or a case with no User message, is refused on save, pointing at the field.
  - **Observation checks** (no Judge): one per User message ("Message 2: a behaviour Observation", passed when one of that type was kept from it; other types beside it don't fail it; "no Observation" for small talk), then "Every quote is word for word". Code already drops a bad quote before saving, so that check reads the step's own answer from the Eval Model Call Log.
  - **Formulation case shape**: the Pattern's `name`, `description`, `situation`, `response` (flat, as top-level form fields are), `observations` (each `{type, stance, description, quote}`) and `expected_knowledge` ("" when none fits). Setup saves each quote as its own one-message Conversation one day apart, the Observations (embedded), and the Pattern as Established with the case's stances.
  - **Formulation checks**: "Links <entry>" passes when the expected entry is among those the Formulations link (a competing one may link another). With none expected, it passes only when the step's answer said `formulation: null` and nothing was saved; an unreadable answer or a Formulation code refused fails it. A failed Formulation call makes the case an Error.
  - **The Judge** runs only when a Formulation was saved. Stored evidence links have no readable reasoning and the "competing explanations" step mostly lives in the model's thinking, so the Judge is shown what the call was shown, its answer and its thinking (from the Eval Model Call Log), with three fixed rules: `evidence`, `competing`, `no_diagnosis`. New Judge prompt `formulation_instructions`, seeded from `judge.yaml` without a migration (the Judge seed adds missing keys).
  - Seed: `observation.yaml` (a-hard-week-at-work, only-small-talk, what-matters-and-what-next) and `formulation.yaml` (says-yes-then-resents-it → People-pleasing, puts-off-the-tax-forms → Procrastination as mood repair, hunts-for-bakeries → none). A test checks each expected entry is a seed knowledge name.
  - Docs: `CONTEXT.md` (Eval and Judge), `evals/README.md` (both Evals; the removed Tagging and Whole-pipeline text taken out), `docs/message-pipeline/README.md` (steps c and c3).
  - Small extras: `pattern_embedding_text` in `core/patterns.py` (so the Eval embeds a Pattern as the app does); the case editor header says "An Observation case" (`caseOf` in `web/src/lib/evals.ts`).
- Paid run, with the owner's OK (run `46810605`, worktree stack, 4 Dec 13:30, from the terminal): 4 passed, 2 failed, 25,571 tokens in and 6,399 out, S$0.0196. The fails are model findings, not code faults:
  - **a-hard-week-at-work**: "My manager moved the deadline up again and I just said yes and stayed at the office until 11pm" came back as an *experience*, not the *behaviour* expected. Arguably both; the owner may want the case to accept either, or the prompt to say when "what they did" wins.
  - **hunts-for-bakeries** (nothing fits): the step linked Values clarification to a happy bakery habit, after weighing null in its thinking, and the Judge failed `no_diagnosis` on clinical-sounding reasoning. This is the stretch the prompt forbids ("Never stretch an entry to fit").
  - says-yes-then-resents-it linked People-pleasing (plus a competing Experiential avoidance); puts-off-the-tax-forms linked Procrastination as mood repair (plus Experiential avoidance). The Judge passed all three rules on both, citing the thinking for `competing`.
- Code review: Standards found no hard violations; fixed the duplicated Pattern embedding text, the helpers placed in `observation_eval.py` and a duplicated User/Zeph choice list. Spec found that a nothing-fits case could pass when the step never really answered (fixed test-first) and that my README edit had deleted the "Where they run" and "How to run" sections (restored). Left as is: the Judge is skipped when nothing was saved (lean, per the spec's "no extra scoring"), and a message passes when an Observation of its type is among others.
- Evidence (4 Dec 2026):
  - Both Evals on the Eval Dashboard: in the worktree stack, Admin → Evals → Cases shows Observation and Formulation tabs with their 3 seeded cases; both edit forms draw every field from the shapes; an edit to hunts-for-bakeries saved through the form reached `eval_cases` (`updated_by` set), then was put back; New run lists "Observation · 3 cases" and "Formulation · 3 cases"; the Judge tab shows the Formulation prompt. `test_an_admin_adds_edits_duplicates_and_archives_a_case_of_every_eval` covers both.
  - Seeded: the 6 cases show as "From the seed files"; `test_the_observation_cases_hold_small_talk_and_several_types`, `test_the_formulation_cases_include_one_where_no_knowledge_fits`, `test_every_seed_case_fits_its_eval_and_keys_are_unique` pass.
  - Unit tests with a scripted model: 12 in `tests/test_eval_runner.py` (pass, fail on small talk / wrong type / made-up quote, unreadable answer; link and Judge rules, wrong link and broken rule, nothing fits passes unjudged, fails when one is written, fails on an unreadable or refused answer, a failed call is an Error), plus the Zeph-line and no-User-message rules in `tests/test_eval_cases.py`.
  - All checks: `ruff check`, `ruff format --check`, `mypy src` clean; `pytest` 2393 passed; web `pnpm lint`, `format:check`, `typecheck`, `test` (889 passed) clean; the Docker web build succeeds after the rebase onto main. Paid run 46810605 as above (owner agreed; 4 passed, 2 failed on model findings).


## For the owner

What to know and remember about these two Evals:

- **Two seed cases failed in the first run, on the model, not the code.** Decide on each:
  - `a-hard-week-at-work`: "said yes and stayed until 11pm" was tagged *experience*, not *behaviour*. Both readings are fair. Either reword the case so only one type fits, or make the Observation prompt say which type wins when a message tells what happened and what they did.
  - `hunts-for-bakeries`: the Formulation step forced "Values clarification" onto a happy habit, which its prompt forbids. Worth a prompt change (e.g. "a Pattern with no cost or difficulty to them usually has no fitting entry"), then re-run the Formulation Eval to check.
- **How to run**: Admin → Evals → New run, tick Observation and/or Formulation, or `make eval EVALS=observation,formulation`. The first run cost S$0.0196 (25,571 tokens in, 6,399 out). A Formulation case costs about 10 times an Observation case.
- **Run them after changing** the Observation prompt or model (Observation Eval), or the Formulation prompt or model, `formulation_knowledge_entries`, or the knowledge base (Formulation Eval).
- **The Formulation Eval uses the dev knowledge seed** (`src/companion/seed/knowledge_base.yaml`, 10 entries), not the knowledge the pipeline loads in prod. A case's expected entry must be a seed entry's name; a test checks this. Results show how the prompt and model behave, not how prod knowledge fits.
- **What a pass means**:
  - Observation: a message passes when *one* of its Observations has the expected type. Extra Observations of other types don't fail it. Small talk must give none.
  - Formulation: "Links X" passes when X is among the linked entries; a competing Formulation may link another. "Links no knowledge entry" passes only when the step answered `formulation: null` and nothing was saved. An unreadable answer, or one that code refused, fails it.
  - The Judge runs only when a Formulation was saved. A nothing-fits case that passes gets no Judge verdicts.
- **The Judge reads the step's thinking.** The `competing` rule depends on the Formulation model's logged thinking, so turning `formulation_thinking` off makes that rule harder to pass. If it starts failing, check that first.
- **Editing the Judge's Formulation prompt** (Admin → Evals → Judge → "Formulation prompt") is safe, but it must still ask for `{"verdicts": [{"rule", "passed", "reason"}]}`, or every rule fails as unreadable. The three rules themselves (`evidence`, `competing`, `no_diagnosis`) are fixed in `core/evals/formulation_eval.py`, not in the case.
- **Not done here**: the Understanding Eval is not yet updated for Formulations in the Read and Curiosities (PRD "Testing Decisions"); that belongs to another issue. `evals/README.md` still mentions old Pattern fields in its Understanding "Agenda case" notes; that belongs to the same work.

## Completion

- Completed: 2026-12-04
- Commit: 1b427780 (merge "Merge branch 'intelligence-07-evals': Observation and Formulation Evals (intelligence-engine issue 07)"); work in 874862b2 "Intelligence engine issue 07: Observation and Formulation Evals", 77d184f2 "Intelligence engine issue 07: review fixes (a nothing-fits Formulation case passes only when the step said so; the deleted Where they run and How to run sections are back in evals/README.md; shared step-alone helpers and the Pattern embedding text)", 3336cc18 "Intelligence engine issue 07: Observation check names say \"an emotion\", not \"a emotion\"", close-out 1b19a9c4 "Intelligence engine issue 07: evidence, criteria ticked, issue archived"
