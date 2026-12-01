# 07 — The Check-in's answer shape shows `"aim": true`

Status: completed
Track: A
Blocked by: 03 (done)

## Parent

Follow-up to issue 03 (`.scratch/zeph-more-intentional/issues/archive/03-the-aim-carries-over-a-break-and-into-check-ins.md`). ADR-0037.

## Why

A Check-in keeps its link to the unfinished Learning Aim only when the model answers `"aim": true`. Issue 03 put that only in the Check-in's input, not in the JSON shape `check_in_prompt` asks for. In the 03 `/run`, the first Check-in leaned on the aim ("last night's numbers") but left `aim` out, so no link was saved and the reply could not pick the aim back up. The owner asked (2 Dec 2026) to fix it now rather than wait for prod to show it.

## What to build

- `check_in_prompt` (seed): the "To send" JSON shape gains an optional `"aim": true`, with a short line saying to add it only when the message opens with the unfinished thing they were shown, and to leave it out otherwise.
- Migration reloads `check_in_prompt` with `reload_prompt_unless_edited`; hand-merge steps in `docs/PROMPT_EDITS_AND_DEPLOYS_GUIDE.md`.
- No code change: `read_check_in_decision` already reads `"aim": true`.

## Acceptance criteria

- [x] The seeded `check_in_prompt`'s send shape shows `"aim": true` and when to add it
- [x] The migration reloads the prompt where unedited and keeps an Admin-edited one; the deploy guide has the hand-merge steps
- [x] Checked in the running app (`/run`): the migration loads the new prompt, and a Check-in model call's instructions hold the new shape
- [x] pytest, ruff, ruff format and mypy pass

## Comments

### 2 Dec 2026: what was built

- `check_in_prompt` (seed): after the plain "To send" shape, three lines: "When your message opens with the unfinished thing you were shown, add "aim": true:", the send shape with `"aim": true`, and "Otherwise leave "aim" out." The plain shape stays first, so the model doesn't add the field to every Check-in. No code change: `read_check_in_decision` already saves the link only when an aim was shown and `"aim"` is true.
- **Migration 0125** (first written as 0124; renumbered after issue 04 merged its 0124 first) reloads `check_in_prompt` with `reload_prompt_unless_edited`; previous seed hash `d3d29250…` (unchanged by issue 04). The deploy guide has a 0125 section with the three lines and where they go, and 0123's old "you don't need to add anything about aim" line now points to it. `docs/message-pipeline/README.md` notes it in the issue 03 entry.
- **Review** (`/code-review`): Standards, no hard violations (hash checked against the saved old seed and `scripts.seed_prompt_hash`); left as judgement calls: tests borrow helpers from other test modules and repeat the per-migration test shape (both the repo's pattern), and the send shape written twice (on purpose, see above). Spec, clean: nothing missing, no scope creep; the hand-merge reproduces the seed when 0123's paragraph is in first.
- **Rebase:** conflicts in the deploy guide and the pipeline README with issue 04's sections; both sides kept (04's 0124 section, then this 0125 one).

### Evidence

- **Tests** (`tests/test_check_in_aim_shape.py`): the seeded send shape shows `"aim": true` and when to add it (red before the seed change); 0125 reloads an unedited prompt (old seed saved in `tests/seed_prompts_before_0125/`) and keeps an Admin-edited one.
- **Checks on the final rebased code:** `ruff check` all passed; `ruff format --check` 512 files already formatted; `mypy src` no issues in 299 files; `uv run pytest` **2960 passed**.
- **Running app (`/run`).** Worktree stack, `make db-copy` copy of real data, real models, the logging chat channel (nothing reached Telegram), owner linked to a fake chat.
  - Before the rebase: the copy migrated and stored the new prompt. One message ("got offered a team lead role today. not sure i even want it tbh") held an aim from the conversation; the Conversation was ended by moving its times back 10 hours, the owner's time zone set to Europe/London on the copy and the Check-in made due. The Check-in model call's instructions held "Otherwise leave "aim" out.", its input showed the unfinished aim, and it answered `{"decision": "send", "kind": "A follow-up", "message": "How's the team lead offer sitting today — is it the same team as the PM, or somewhere else?", "aim": true}`; the Check-in saved `learning_aim_reply_plan_id`.
  - After the rebase: a fresh copy migrated 0112 → 0125 with no "Kept the stored" warning and stored `check_in_prompt` holds both 0123's paragraph and the new send shape. (A "Kept the stored check_in_prompt" line in the same log came from the first start on the stale pre-rebase copy, which already held the new text; it was replaced by the fresh copy 25 s later.)

## Completion

- Completed: 2026-12-02
- Commits: `0e37e75f` "Zeph more intentional issue 07: the Check-in's answer shape shows "aim": true", `9ddf6b2b` "Intentional issue 07 done: archive the issue with evidence"; merged to main in `c6e06016` "Merge branch 'intentional-07-check-in-aim-shape': the Check-in's answer shape shows "aim": true (intentional issue 07)"
- Checks on the final code: `uv run pytest` 2960 passed; `ruff check`, `ruff format --check` and `mypy src` clean.
