# 06 — Voice examples and Learning Aim Eval cases

Status: ready-for-agent
Track: B
Blocked by: 01, 02, 03, 04

## Parent

`.scratch/zeph-more-intentional/PRD.md` (user stories 61–65, 70–73). Decisions 17, 19, 21 in `.scratch/zeph-more-intentional/grill-decisions.md`. ADR-0037.

## What to build

Zeph's voice is shown by example, and the Learning Aim's behaviour can be checked before prompt changes ship.

- **Voice examples in `persona`** (read by the Reply and Check-ins; `response_prompt` unchanged): 6 to 8 contrast pairs (a moment, "not this", "like this"), marked "for feel only, never reuse these words", covering: a casual reply, a practical task question, good news, a bad day, asking toward a Learning Aim at an opening, picking an aim back up after a break, letting a question go, and a Check-in opener.
  - Draft them from the owner's own prod chats (`ssh zeph-deploy`, **read only**; the Model Call Log keeps full content only for the owner's chats; never use another User's messages). Replies that landed are "like this", ones that missed are "not this".
  - **Owner step:** put the drafts in this issue's Comments and stop for the owner to edit them before they go in the seed.
  - Seed change plus a migration with `reload_prompt_unless_edited`; hand-merge steps in `docs/PROMPT_EDITS_AND_DEPLOYS_GUIDE.md` (prod `persona` is edited).
- **8 Understanding Eval cases**, keys starting `aim-`, drafted for the owner, not run: bad news not struggling (aim from the conversation, asked at an opening, not in the first reply); aim shifts when the topic is spent (`changed_because` set, nothing pressed); already answered (not asked, marked learned); back after a break (aim picked up naturally); practical chat (task question fine, no forced turn); last day to ask (asked at a pause); struggling (listening questions only); brushed off (set aside, not pressed). Judged by rules on the reply, plus checks on the plan's `learning_aim` fields (add the check to the case shape if none can read it). **Evals cost money:** list the estimate; the owner runs them with `make eval EVALS=understanding CASES=aim-…`.

## Acceptance criteria

- [ ] The owner approved the voice pairs (recorded in Comments), and they are in the seeded `persona`; its migration keeps an Admin-edited Persona; the deploy guide has its hand-merge steps
- [ ] The 8 `aim-` cases are in the seed and load on the Dashboard's Eval cases, each with its rules and field checks
- [ ] The estimate for running all 8, and for one, is in Comments
- [ ] Checked in the running app (`/run`): a reply after the Persona change reads in the new voice; the cases show on the Dashboard
- [ ] pytest, ruff, ruff format and mypy pass

## Blocked by

- 01, 02, 03, 04 (`.scratch/zeph-more-intentional/issues/`)
