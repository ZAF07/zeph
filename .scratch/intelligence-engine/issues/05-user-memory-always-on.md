# 05 — User Memory is always on

Status: ready-for-agent
Track: B
Blocked by: 02

## Parent

`.scratch/intelligence-engine/PRD.md` (section "What is replaced"; user stories 26–28).

## What to build

Remove the User Memory off setting everywhere: the Dashboard toggle, the chat setting tool, the stored per-User setting, and every "while User Memory is off" branch in the reply path, Conversation end and Check-ins. Users can still delete single memories, use Delete My Data and delete their account. Onboarding and AI Notice wording say plainly that Zeph remembers what they share. Copy changes go through Copy slots (ADR 0019); Dashboard changes follow `web/design/README.md` and the pixel test.

## Acceptance criteria

- [ ] No setting, toggle, chat tool or code branch for User Memory off remains; a User who had it off is now treated as on
- [ ] Asking Zeph in chat to turn memory off gets a plain answer that it can't, plus how to delete memories or data
- [ ] Onboarding and the AI Notice say Zeph remembers
- [ ] Delete My Data and Account Deletion still work
- [ ] All checks pass; `/run` shows the new wording and the chat answer in the running app

## Notes

- Blocked by 02 only so Track B works in order; it doesn't need 02's code.
- Docs: an ADR "User Memory is always on"; update User Memory and Feature in `CONTEXT.md`.

## Comments
