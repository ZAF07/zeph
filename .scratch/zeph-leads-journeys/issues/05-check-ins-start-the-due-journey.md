# 05 — Check-ins start the Due Journey

Status: in-progress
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

### 10 Dec 2026: plan and decisions (started after 01 and 03 were completed)

- **A fixed-behaviour Kind.** `check_in_kinds.starts_due_journey`, seeded as "Picking up where we left off" (seed file for fresh installs, migration 0165 for existing ones, unless the name is taken). Admins edit its name and description, not what it does; the Admin card shows a locked "Starts the Due Journey" tag. Never woven into a reply (`has_fixed_behaviour`).
- **Same Due Journey as the Director.** The Director's listing and Due Journey code moved to `core/due_journeys.py` (`DueJourneyFinder`), so the Check-in uses the same rules (weekly cap, active limit, rests, agreed times, order). Between Conversations there is no current Direction, natural stop or commitment check.
- **When it is offered.** `decide_check_in` keeps it among the Kinds, so Check-ins off, the pause, Quiet Hours, the Daily Message Limit and the Ignore Threshold all apply first. Check in Now never offers it (it goes past those). The service drops it unless a Due Journey is found and the latest Conversation's newest Understanding isn't struggling; these reads happen only for Users the model is asked for, like the photo and Curiosity reads.
- **What the Check-in model is told.** The Journey's plain name and stage. Understand: a quiet Explore-style question about their life, with the Formulation's exploration questions "for you only", never the reason (the hypothesis is never shown). Reflect or Act not started: the stage invitation in the spirit of the Admin-edited start lines. Started: a one-line re-anchor.
- **The reply.** `check_ins.journey_id` is kept. A reply that opens the Conversation writes a Direction record on that Journey (`CHECK_IN_REASON`, 0 turns, like a Follow-up) and a Journey ask on its next step raised by Zeph, so judging reads "not now", a time or a no at Conversation end. The Director prompt holds it like a Follow-up's and goes Casual on "not now", a time or no, also for an invitation the Check-in carried (the issue's rule; issue 03 holds the stage for an invitation asked in chat).
- **Weekly cap.** The start counts when the reply opens the Conversation (the ask has `starts_journey`). A Check-in that gets no reply started nothing, so it doesn't count; it still counts toward the Check-in limits.
- **Prompts.** `conversation_director_prompt` and `check_in_prompt` reloaded by 0165 with `reload_prompt_unless_edited`. The Reflect/Act invitation note (code) now says a yes to the Check-in's invitation is a yes to now.
