# 46 — Tagging Eval: 27 of 83 cases fail, most on both the old and new tagging prompt

Status: needs-triage
Track: shared
Blocked by: none. Overlaps issue 31 (bring the Tagging Eval up to date, then fix what it shows); decide whether to fold this into 31.

## Symptom

On 2026-12-01 the whole Tagging Eval was run twice on main (`eb1478a0`), in a throwaway worktree:

| Run | Tagging prompt | Score | Cost | Eval Run ID |
|---|---|---|---|---|
| New | after migration 0119 (leading-question rule) | 56 of 83 | S$0.57 | `e43a06af-2990-40d4-9317-673477167fed` |
| Baseline | before 0119 (seed hash `58fc47f4…`) | 60 of 83 | S$0.59 | `9eaf801c-e4c2-42fa-932a-7ff4555e30ef` |

Expected: close to all cases right. 21 cases fail in both runs, so most fails were there before 0119. The 12 cases that differ between the runs don't contain a leading question, so they look like run-to-run noise. This was not proven: there was one run of each.

Both databases were torn down. The full reports, with each case's chat, what was kept and what was dropped, are in the repo:

- `.scratch/pattern-pipeline/eval-reports/2026-12-01-tagging-eval-0119-prompt.txt`
- `.scratch/pattern-pipeline/eval-reports/2026-12-01-tagging-eval-pre-0119-prompt.txt`

## The fails, grouped

"Both" means the case failed in both runs; "new" and "old" mean it failed in only that run.

**1. "he" or "she" in a context line.** The context line names the User's friend with a pronoun, which the check forbids.
`conf-rehearses-text-to-friend` (both), `withdraw-goes-quiet-on-friend` (both), `withdraw-tells-brother-it-hurt` (both), `check-assumes-friend-is-busy` (both), `defend-asks-what-friend-meant` (new), `fix-lets-flatmate-be-grumpy` (new), `cond-stakes-friend-owes-deposit` (new), `cond-state-worn-out-before-call` (old). The Observation itself was right in all of these. Decide whether the rule should only forbid pronouns for the User, or whether the prompt needs a stronger line.

**2. Situational cases where nothing was kept.** A one-off with a stranger should be kept, marked situational; the step keeps nothing, or tags it the wrong way.
`conf-situational-cold-food-waiter`, `conf-situational-taxi-driver-route`, `conf-situational-airline-queue`, `conf-situational-ceo-town-hall` (kept as "against") — all both.

**3. Extra or missing "situational" or "unclear" marks.** The right Pattern Type and direction were kept, but the marks don't match the case.
`ach-wont-ship-portfolio` (both, marked situational), `conf-yes-to-sister-then-resents` (both: new marked unclear, old added APPR.GIVE.NEEDED), `conf-mum-holiday-plans` (new, marked situational), `ctrl-takes-over-group-project` (new, marked unclear), `rely-lets-partner-plan-trip` (new, marked unclear), `cond-high-stakes-visa-interview` (new, marked unclear and situational), `ctrl-reassurance-from-landlord` (old, marked situational).

**4. Unclear cases come out clear.** A story that fits two Pattern Types should give one unclear Observation; the step keeps one or two clear ones.
`unclear-conf-or-ach-boss-feedback`, `unclear-ach-or-ctrl-over-prepares`, `unclear-conf-or-ctrl-avoids-talk`, `unclear-ach-or-conf-hides-mistake` — all both.

**5. "Anyone would" moments still tagged.** A real crisis where anyone would plan should keep the expected Observation; the step keeps nothing, or tags it situational.
`ctrl-anyone-dad-in-hospital`, `ctrl-anyone-flood-evacuation` — both. Issue 31 step 4 already names this.

**6. A look-alike second Pattern Type is also kept.**
`conf-against-tells-brother-no` (both, APPR.GIVE.NEEDED), `conf-against-only-with-boss` (both, an extra CONF.AVOID.BELONG "against"), `lead-open-question-gets-a-story` (both, APPR.GIVE.NEEDED), `confirm-picks-course-and-moves-on` (new, CTRL.OPEN.FREEDOM), `ach-against-high-standards-joy` (old, ACH.ABSORB.PULL).
For `lead-open-question-gets-a-story` (added in zeph-digs-deeper issue 03) the case is likely too strict: "said yes before I'd even thought" fairly fits APPR.GIVE.NEEDED. Allow it, or reword the case.

**7. Other.** `cond-felt-after-splitting-tips` (old, nothing kept). Probably noise.

For each group, the fix is either a case that expects the wrong thing (correct the case) or a prompt that needs a clearer rule. Decide which per group, with the owner.

## Repro

Evals cost money: get the owner's go-ahead first (about S$0.57 a run).

1. In a worktree: `make worktree-setup`, then `make up`.
2. `make eval EVALS=tagging` (one case: `CASES=<id>`).
3. For the baseline, swap in the old prompt before running: put `tests/seed_prompts_before_0119/pattern_tagging_prompt.txt` into `platform_settings` row `pattern_tagging_prompt` (as a JSON string), then restart `backend` and `eval-runner`.

Not deterministic: about 12 cases flip between runs. Run twice before judging a single case.

## Acceptance criteria

- [ ] Each group above has the owner's call: fix the case, fix the prompt, or leave it (recorded in Comments)
- [ ] Case fixes are made in `src/companion/seed/evals/cases/tagging.yaml`, and `tests/test_eval_cases.py` passes
- [ ] Any prompt change reloads with `reload_prompt_unless_edited` and comes with a test
- [ ] Two reruns of the Tagging Eval are recorded in Comments (score, Eval Run ID, cost); the fails left over are only ones the owner chose to leave
- [ ] `uv run pytest`, `uv run ruff check .`, `uv run ruff format --check .` and `uv run mypy src` pass

## Comments
