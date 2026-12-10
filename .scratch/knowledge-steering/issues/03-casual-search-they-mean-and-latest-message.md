# 03 — Casual search: "They mean" plus the latest message

Status: ready-for-agent
Blocked by: —

PRD: `.scratch/knowledge-steering/PRD.md`. Decision D6 in `GRILL.md`. Read `docs/message-pipeline/README.md` first.

## What to build

The Casual knowledge search stops using the User's last 8 texts.

- **Meaning search:** the Understanding's "They mean" line plus the latest message (with its Replied-to Text, as today).
- **Word search:** the latest message only (with its Replied-to Text).
- Building the search text is a pure function in core, so the stage planners can build theirs alongside it in issue 04.
- The Life Threads "texts to search" setting is no longer used for knowledge. Life Threads keep using it.
- Don't touch how entries are formatted for prompts (issue 01 does that).
- Update the Knowledge entry in `CONTEXT.md` and the Recall part of `docs/message-pipeline/README.md`.

The owner sets the closeness bar from 55 back to 60 in the Dashboard. No code change; just remind them in Comments.

## Acceptance criteria

- [ ] Search text rules: meaning = "They mean" + latest message; words = latest message; "They mean" empty → latest message only (Seam 2)
- [ ] After a long chat about friends, "the 'i' was just a typo 😁" shows no candidates to the Casual Planner (Seam 1, real Postgres and published knowledge)
- [ ] "Hmm say more" with "They mean" about holding someone to a standard they don't meet → "Should" statements is a candidate (Seam 1)
- [ ] Knowledge base Postgres tests cover searching with the new text
- [ ] Checked in the running app (`/run`): the two messages above, with the candidates shown in the Model Call Log; evidence in Comments
- [ ] `uv run ruff check .`, `uv run ruff format --check .`, `uv run mypy` and `uv run pytest` pass

## Out of scope

- The closeness bar value (owner, Dashboard)
- Stage planner searches (issues 04–06)

## Comments
