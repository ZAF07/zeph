# 07 — The Check-in's answer shape shows `"aim": true`

Status: ready-for-agent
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

- [ ] The seeded `check_in_prompt`'s send shape shows `"aim": true` and when to add it
- [ ] The migration reloads the prompt where unedited and keeps an Admin-edited one; the deploy guide has the hand-merge steps
- [ ] Checked in the running app (`/run`): the migration loads the new prompt, and a Check-in model call's instructions hold the new shape
- [ ] pytest, ruff, ruff format and mypy pass
