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

## Comments

### Notes from issue 03 (11 Dec 2026)

- **"Today's" model pair has changed.** A read-only check on prod (11 Dec 2026, ~20:50 SGT) found `understand_stage_planner_model` = Claude **Sonnet** 5.5, not Haiku. Understanding, Director and Step Check are Haiku 5.5; Casual Planner and reply are Sonnet 5.5; Fit Check and Safeguard are deepseek. Re-check before the replay, and label the pairs from what prod really runs.
- **Worktree replay setup that worked** (issue 03's /run, details in its archived Comments):
  - Swapping only `CHAT_CHANNEL_ADAPTER=load_test` isn't enough. The backend also needs `LOAD_TEST_RUN=true` (and `TELEGRAM_WEBHOOK_REGISTER=false`). Put them in a compose override file passed with `-f`, on top of `docker-compose.yml`.
  - Make the fake User an **Admin** (`users.role = 'admin'`). Otherwise the Model Call Log keeps no call content, and you can't see what the planner or Fit Check were shown.
  - Seed with `add_onboarded_user` from `scripts/load_test/test_data.py` (needs `PYTHONPATH=.`), then insert the Pattern and Formulation and save `understand_journey_for(...)`.
  - Post texts to `/telegram/webhook` with the `X-Telegram-Bot-Api-Secret-Token` header.
  - To end a Conversation, move `conversations.started_at/last_message_at`, `conversation_messages.sent_at`, `stage_plans/understandings/directions.made_at` back an hour. Don't wait out the gap. The end steps take a few minutes; Move Outcomes run near the end.
  - After a rebase that adds migrations, run `down --volumes` and start fresh. An old database stamped with a reused number skips the new migration.
- **What to look for in the replay:**
  - **Either/or questions still slip through.** One reply in issue 03's run ended "Easy, or a bit flat?" (seed prompt, Sonnet planner). Check the "no either/or" target closely in every pair.
  - **Ideas close to the theory at Explore.** Since issue 03, an item other than the Formulation's own may be voiced at Explore. A mechanism near the possible reason (e.g. Safety behaviours next to "protect themselves by expecting less") could hint at it. Flag any reply that comes close.
  - **The target does show with the Fit Check.** At Explore, "I shouldn't be setting expectations on them. Gotta let them be who they are." → Fit Check picked Dichotomy of control, "Should" statements and Trying to control the uncontrollable; the planner led with Offer a perspective and the reply said "…the wish for friends who reach out [doesn't have] to go… How they show up isn't yours to decide. How much you put in… still is." That's a baseline to compare pairs against.
- **Prod counts:**
  - Move Outcomes now include Moves made on **any Journey's Stage Plans** (Understand, Reflect, Act), not only Casual Plans (`planned_replies` in `core/move_outcomes.py`). Count "Offer a perspective and its Move Outcome" from `move_outcomes` where `move = 'Offer a perspective'`. Move Outcomes kept before issue 03 deployed have no Journey Moves, so the baseline is Casual-only.
  - Whether the Move was picked: `stage_plans.form->>'lead_move'` / `'support_move'` and `casual_plans.lead_move` / `support_move`.
- **Prod deploy notes:** prod's Understand Stage Planner prompt is the owner's own rewrite, so 0184 and 0186 both keep it. Do 0184's hand-merge steps, then 0186's (both in `docs/PROMPT_EDITS_AND_DEPLOYS_GUIDE.md`). Until then, prod plans never set `asks_question` and never hear "say the substance". A replay meant to show prod's behaviour should use prod's merged prompt, not the seed. 0186's Moves changes (new Move, Mirror line, Understand Moves list, rule-outs for Ask more and Be heard) need nothing by hand.
