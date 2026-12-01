# 03 — The aim carries over a break and into Check-ins

Status: ready-for-agent
Track: A
Blocked by: 01

## Parent

`.scratch/zeph-more-intentional/PRD.md` (user stories 30–34, 55–60). Decisions 9, 12, 16 in `.scratch/zeph-more-intentional/grill-decisions.md`. ADR-0037.

## What to build

When a User steps away and comes back, Zeph picks up where it left off; a Check-in can open with an unfinished aim.

- **Over a break:** where the Reply Plan is shown the previous Conversation's "where we were" (only while that Conversation is among Recent Messages), it is also shown that Conversation's last Learning Aim with what was learned and what is missing. The quiet gap is unchanged.
- **Into Check-ins:** the Check-in decision's input gains the last unfinished aim (the last Conversation's last Reply Plan's aim, status learning or set aside, not brushed off, not engaging). `check_in_prompt` gets one line: a follow-up or "something I've been wondering" may open with it when it fits; never say what Zeph wants to learn. The Check-in keeps a link to the aim it carried; the first Reply Plan after a reply to that Check-in is shown it as the aim to pick back up.
- No new Check-in Kind. Frequency, quiet hours, the weekly Curiosity Check-in cap and "never when struggling" are unchanged.
- Migration for any new link column and to reload `check_in_prompt` with `reload_prompt_unless_edited`; hand-merge steps in `docs/PROMPT_EDITS_AND_DEPLOYS_GUIDE.md`. Update `CONTEXT.md` (remove "not built yet" from the Check-in note once built) and `docs/message-pipeline/README.md`.

## Acceptance criteria

- [ ] The first Reply Plan after a quiet gap is shown the previous Conversation's last aim, learned and missing; not once that Conversation is out of Recent Messages
- [ ] The Check-in model is shown the last unfinished aim, and not one brushed off or engaging
- [ ] A reply to a Check-in that carried an aim starts a Conversation whose first Reply Plan is shown that aim
- [ ] The seeded `check_in_prompt` has the new line; its migration keeps an Admin-edited prompt; the deploy guide has its hand-merge steps
- [ ] Checked in the running app (`/run`): an aim set, the Conversation ended by moving times back (not waiting), the next message's Reply Plan shows the carried aim; a Check-in made due the same way is shown it
- [ ] pytest, ruff, ruff format and mypy pass

## Blocked by

- 01 (`.scratch/zeph-more-intentional/issues/01-a-learning-aim-held-across-a-conversation.md`)
