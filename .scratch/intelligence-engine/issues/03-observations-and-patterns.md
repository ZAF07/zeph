# 03 — Observations and Patterns at Conversation end; Patterns tab back

Status: ready-for-agent
Track: A
Blocked by: 01

## Parent

`.scratch/intelligence-engine/PRD.md` (sections "Observations", "Patterns"; user stories 3–6, 29, 30).

## What to build

After Life Threads, two new Conversation-end steps run.

**Observations**: one model call reads the User's messages from the ended Conversation and extracts only meaningful things. It uses the 7 types; each Observation comes from one message, with the exact quote and situation, behaviour, thought, emotion and outcome where present. Code drops any Observation whose quote isn't word for word in its message. Each Observation is embedded. When Message Retention deletes the message, `message_id` becomes empty and the quote stays.

**Patterns** (skipped when no new Observations): one model call is shown the new Observations, the User's existing Patterns and their closest earlier Observations by meaning. It links each Observation to a Pattern (supports, contradicts or unclear, with reasoning), or creates a Pattern when at least 2 Observations share a similar situation and response. Code sets the status: Emerging (2–3 supporting), Established (4 or more, from at least 2 situations or Life Threads), Faded (no new support in an Admin-set number of days, starting at 90).

**Patterns tab**: bring it back on the Memories page from the new table (name, description, situation → response, status), with delete. Follow `web/design/README.md` and the pixel test (ADR 0018).

Each new prompt is a Platform Setting.

## Acceptance criteria

- [ ] A Conversation with a meaningful story stores Observations with the right message, type and exact quote; a small-talk Conversation stores none
- [ ] An Observation whose quote isn't in its message is dropped (plain code test)
- [ ] Two similar Observations from different Conversations create one Emerging Pattern with both as supporting evidence; the status rules are covered by plain code tests
- [ ] A Conversation with no new Observations makes no Pattern call
- [ ] After Message Retention runs, the Observation's `message_id` is empty and its quote is kept
- [ ] The Patterns tab shows and deletes the new Patterns; the pixel test passes
- [ ] All checks pass; `/run`: two Conversations in the running app produce Observations and a Pattern, seen on the Patterns tab

## Notes

- Docs: update Observation and Pattern in `CONTEXT.md` and the Conversation-end steps in `docs/message-pipeline/README.md`.

## Comments
