# Formulation plain names come out as cut-off hypothesis openings

Status: completed

## Symptom

In prod, two of Fauziah's Formulations (made 4 Dec 2026, both at 13:27:29) have broken plain names:

| plain_name | hypothesis starts with |
|---|---|
| `another possibility:` | "Another possibility: because her children no longer need her day to day, …" |
| `one way to see it: at home she` | "One way to see it: at home she may be quietly filling in …" |

Expected: a short name in the User's terms, like her other Formulations have ("savouring time alone after caring for others").

Impact: the name is used for her Understand Journeys (`journey_name`, `journey_plain_names`) and in the planners' Journey lists, so Zeph and the Dashboard see these names. No crash.

Found with read-only selects on prod (`formulations` joined to `users` where name is Fauziah).

## Repro

Looks deterministic from the code: `plain_name_from` in `src/companion/core/journey_rules.py` is the fallback when the Formulation call gives no `plain_name`. It keeps the text before the first comma, semicolon, "because" or "since", and only strips a "They/You/The user may …" opening. A hypothesis starting with "Another possibility: because …" or "One way to see it: …" keeps that framing phrase as the name.

```python
plain_name_from("Another possibility: because her children no longer need her ...")
# -> "another possibility:"
plain_name_from("One way to see it: at home she may be quietly filling in ...")
# -> "one way to see it: at home she"
```

Not yet checked: why the Formulation call gave no `plain_name` for these two.

## Suspected location

- `src/companion/core/journey_rules.py` `plain_name_from`, with `HYPOTHESIS_OPENING` / `HYPOTHESIS_REASON`.
- Its caller `src/companion/core/formulations.py:430` (`proposal.plain_name or plain_name_from(...)`).

## Acceptance criteria

- [x] A hypothesis with a framing opening ("Another possibility:", "One way to see it:") no longer gives a name made of that opening
- [x] A test covers the fixed behaviour
- [x] Decide what happens to the two broken names already in prod (owner call; prod is read-only for agents)
- [x] `uv run pytest`, `uv run ruff check .`, `uv run ruff format --check .` and `uv run mypy src` pass

## Comments

### Diagnosis (10 Dec 2026)

**Loop:** a script calling `plain_name_from` on the two prod hypotheses; red on both, output matches prod exactly, 0.3s.

**Confirmed cause:** all 16 prod Formulations were made on 4 Dec, before the `plain_name` column existed. Migration 0149 (`name_formulations`) filled the column for every stored Formulation with its own copy of `plain_name_from`. That copy only strips "They/You/The user may …", so hypotheses that open with "One way to see it:", "Another possibility:" or "It may be that" kept the opening as the name. Formulations the model later revised got a real name from the model (`plan_update` takes `proposal.plain_name`). The ones never revised (`updated_at = created_at`) still have the migration's name.

**Ruled out:** the model leaving `plain_name` out for new Formulations. Prod's `formulation_prompt` and `formulation_at_once_prompt` both ask for it, and the broken rows are older than the column.

**Size in prod (read-only selects):** 8 of 16 Formulations, across 3 Users (zaf 2, Drey 4, Fauziah 2).

**Still a risk:** `plain_name_from` in `journey_rules.py` is still the fallback when the model leaves the name out (`formulations.py:430`, `act_ask.py:547`, `gap_rules.py:360`, `journeys.py:479`), and it has the same flaw. Careful: stripping "Another possibility:" alone leaves "because …", which splits to an empty name.

**Open (owner call):** how to fix the 8 stored names. Options: a migration that renames rows whose name looks like a cut-off opening, using the fixed function; or leave them until the model revises each Formulation.

### Fix (10 Dec 2026, branch `worktree-plain-name-fix`)

**Owner decision:** fix the function and add a migration that renames only the cut-off names.

- `plain_name_from` (`journey_rules.py`) now cuts a framing opening ("One way to see it (is that):", "Another possibility:", "It may be that") and a leading "because …," clause, and strips "She/He may" too. New tests: `test_a_plain_name_leaves_out_the_hypothesis_framing` (red before, green after).
- Migration `0167_rename_cut_off_plain_names` renames a Formulation only when its hypothesis opens with framing and its name is still exactly what 0149 wrote. Test: `tests/test_rename_cut_off_plain_names_migration.py` (red before, green after; a model-given name and an unframed name are kept).

**Evidence**
- Dry run of 0167's logic on the 16 prod rows (read-only select, nothing written): `8 of 16 renamed`, exactly the 8 bad ones, e.g. `'another possibility:' -> 'be on alert for signs of not being'`, `'one way to see it: at home she' -> 'at home she may be quietly filling in'`, `'it may be that they come back lifted' -> 'they come back lifted'`. The 8 good names are kept.
- Running app: worktree stack at 0166 with Fauziah-like rows; backend restart ran prestart's migrate to 0167; names became `be on alert for signs of not being`, `at home she may be quietly filling in`, and `questioning whether alone time is allowed` was kept.
- Checks: `ruff check` all passed, `ruff format --check` 1374 files formatted, `mypy src` no issues in 364 files, `pytest` 3305 passed.

**Caveat:** the backup name is still a crude cut (max 8 words, can stop mid-phrase, e.g. "…of not being"). It only runs when the model gives no name.

**Merged:** commit `3c1ab458`, merge `81eb2098`, pushed to main. Prod (at 0166) renames the 8 names when 0167 deploys.

## Completion

- Completed: 2026-12-10
- Commit: `3c1ab458` (fix), merge `81eb2098`, archive `dff7343a`
