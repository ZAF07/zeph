# 05 — Check-ins start the Due Journey

Status: ready-for-agent
Type: feature
Track: A
Blocked by: 01, 03
Grill: Q4

## What to build

A Check-in can start or carry on the User's Due Journey, at any stage. This is not a Journey Follow-up: Follow-ups are only for a time the User agreed, and they stay as they are.

- **Understand:** the Check-in opens with an Explore-style question about their life where it touches the pattern ("how did things land with your sister?"). It never says the reason.
- **Reflect and Act:** the Check-in carries the stage invitation (unstarted) or re-anchors (started).
- The User's reply starts the Conversation on that Journey. The Director holds it, like a reply to a Follow-up today. "Not now", another time, or a "no" go to Casual and are judged as usual.
- It counts toward the Check-in limits. A start counts toward the weekly cap; carrying on doesn't (issue 02).
- It is never sent while the User's latest state is struggling, never when Check-ins are off, and never inside Quiet Hours or a Check-in Pause.
- The Check-in decision chooses it like any other Kind. Use a fixed-behaviour Check-in Kind for it (Admins can edit the wording but not what it does), in the same way as the existing fixed Kinds.

## Acceptance criteria

- [ ] Running-app test: a User with a Due Understand Journey gets a Check-in that asks an Explore-style question with no hypothesis. Their reply starts the Conversation with Direction Understand on that Journey, and Explore is in progress.
- [ ] Running-app test: a Due unstarted Reflect Journey gets a Check-in with the invitation. "Now" in the reply starts Meaning.
- [ ] Running-app test: no such Check-in while struggling, with Check-ins off, or during a Check-in Pause. The weekly cap counts a start.
- [ ] Migration test: the new Check-in Kind is seeded.
- [ ] `/run` in the worktree with `CHAT_CHANNEL_ADAPTER=load_test`: the Check-in job sends the Due Journey Check-in, and a reply carries it on.

## Blocked by

- 01
- 03

## Comments
