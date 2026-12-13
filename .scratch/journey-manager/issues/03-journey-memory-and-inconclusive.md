# 03 — Journey memory, and Inconclusive

Status: ready-for-agent
Type: feature
Track: A
Blocked by: 01, 02
Grill: Q2, Q3 (memory updates, after-send), Q4 (Inconclusive)
PRD stories: 6–11, 19–20, 33–39, 51

## Parent

`.scratch/journey-manager/PRD.md`

## What to build

Zeph remembers what happened on a Journey and sees it every turn.

- **Journey questions** (new table, User Memory): question, why, state, status `queued` / `asked` / `answered` / `held`, held reason, asked at, the answer in their words with context. Not Curiosities.
- **Matching words:** each kept quote is marked `fits` / `does_not_fit` / `unclear` with the part of the Formulation it speaks to (extend the existing quote-with-context store).
- **Knowledge offered** (per Journey): item version, what Zeph said, `landed` / `did_not_land` / `no_reaction`.
- **The planner's form** says its question, if any, and whether it is asked now or queued (with why). **After the send**, code moves an asked question from queued to asked; a planned reply that was never sent leaves it queued. Knowledge offered is logged after the send.
- **The Journey check** (from 01) also answers `memory_updates`: questions answered (with quote), words that fit or don't, how offered knowledge landed, and a sharper scope. Code applies them under the word-for-word rule.
- **"Journey so far" block** in the planner's input: Formulation and scope, matching words, asked and answered, queued, knowledge offered. Replaces the "earlier plans" guessing for these things.
- **Inconclusive:** the check may answer `inconclusive` (explored, still unsure, the talk has stopped moving; never a counter). Zeph's next reply says so plainly and leaves it; the Journey rests and is not Due until new words matching the Formulation are kept, then it is active again.
- Delete My Data and Account Deletion remove all of it; Admins see counts only.

## Acceptance criteria

- [ ] A question asked is shown as asked, and once answered as answered with their words; the planner is not shown it as open (World test)
- [ ] A queued question whose reply was never sent stays queued (World test)
- [ ] Knowledge offered is logged after the send, and the check's "landed" is kept (World test)
- [ ] "Didn't I already tell you this?" case: an answered question is in the block, so the planner sees it (World test)
- [ ] Inconclusive rests the Journey; new matching words make it Due again (tests)
- [ ] Delete My Data removes Journey questions and knowledge offered (test)
- [ ] `/run`: a scripted 6-turn chat shows the block growing turn by turn in the planner's logged input
