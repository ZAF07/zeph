# 05 — Replay, model pairs and prod counts

Status: ready-for-agent
Type: verification
Track: either
Blocked by: 01, 02, 03, 04, 06
Grill: Q10
PRD stories: 37–39

## Parent

`.scratch/knowledge-led-replies/PRD.md`

## What to build

Proof, for the owner, that Zeph now guides, and the evidence to choose its models. Little or no product code.

- **Replay.** In a worktree, with the real knowledge loaded and a fake User (swap only `CHAT_CHANNEL_ADAPTER=load_test`), set up the owner's Journey as it stood (Understand, step Validate, the "getting sharp or going quiet" Formulation on Rejection sensitivity, the Life Thread about the Singapore friends) and send the owner's own messages from 11 Dec 2026, 13:05–13:16 SGT, in order. Rebuild the data from read-only prod selects; never copy owner data out of prod wholesale.
- **Four model pairs** (Understand Stage Planner / Response Composer), set through Admin settings: Haiku / Sonnet (today), Sonnet / Sonnet, Sonnet / Haiku, Haiku / Haiku. These calls cost little but are real model calls: tell the owner the expected spend before running.
- **For each pair, record:** every reply word for word; the Fit Check's picks; the planner's Read, aim, Move and chosen items; cost and wait per reply.
- **The owner judges** each pair against the target behaviour: 13:07 → drop the expectation, keep the wish; 13:11 → kept the want, dropped the demand; offer, one open question, then no question in the next reply; no talk of "my theory"; no either/or.
- **Prod counts.** Read-only selects, per User per week, in the User's own time zone, written into `docs/message-pipeline/README.md` or a script in the prod-select style: Journey replies that used a Knowledge Item; question-led Journey replies two in a row; Offer a perspective picked and its Move Outcome; step verdicts applied at Conversation end; the Fit Check picking nothing. Run once on prod for a baseline (the owner's chat: 0 of 9 used knowledge).
- **Fix what the replay shows.** Prompt wording that misses the target is fixed here, with the owner's say; anything bigger gets its own issue.

## Acceptance criteria

- [ ] The replay data is set up by a repeatable script or steps, written in Comments
- [ ] All four model pairs replayed; replies, picks, plans, cost and wait per reply set side by side in one file the owner can read (path in Comments)
- [ ] The owner has judged each pair and chosen the models; the choice and the reason are in Comments
- [ ] In the chosen pair's replay: no two question-led replies in a row, no either/or with two prepared answers, a Knowledge Item used in most Journey replies, the 13:11 ask answered first
- [ ] Prod count selects written and run once read-only; baseline numbers in Comments, with the time zone named
- [ ] No Eval was run without the owner's go-ahead
- [ ] Prod deploy notes: the hand-merge steps from issues 01 to 04 gathered in one list for the owner
- [ ] `/post-implement` run on issues 01 to 04 before this one is closed

## Blocked by

- `.scratch/knowledge-led-replies/issues/01-understand-stage-planner-guides.md`
- `.scratch/knowledge-led-replies/issues/02-fit-check-reads-every-knowledge-card.md`
- `.scratch/knowledge-led-replies/issues/03-offer-a-perspective-and-ideas-at-any-step.md`
- `.scratch/knowledge-led-replies/issues/04-conversation-end-verdicts-count.md`
- `.scratch/knowledge-led-replies/issues/06-casual-says-the-substance.md`
