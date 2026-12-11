# 05 — Replay, model pairs and prod counts

Status: completed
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

- [x] The replay data is set up by a repeatable script or steps, written in Comments
- [x] All four model pairs replayed; replies, picks, plans, cost and wait per reply set side by side in one file the owner can read (path in Comments)
- [x] The owner has judged each pair and chosen the models; the choice and the reason are in Comments
- [x] In the chosen pair's replay: no two question-led replies in a row, no either/or with two prepared answers, the 13:11 ask answered first
- [ ] In the chosen pair's replay: a Knowledge Item used in most Journey replies. **Not met** (plans named one in 2 of 6 turns). The owner chose to close 05 with this open and carry it in issue 08 (and the question-rule bug the re-run showed in issue 07), 12 Dec 2026.
- [x] Prod count selects written and run once read-only; baseline numbers in Comments, with the time zone named
- [x] No Eval was run without the owner's go-ahead
- [x] Prod deploy notes: the hand-merge steps from issues 01 to 04 gathered in one list for the owner
- [x] `/post-implement` run on issues 01 to 04 before this one is closed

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

### Replay setup (11 Dec 2026, ~22:30–23:30 SGT, Asia/Singapore)

Repeatable, from the worktree root (files in `.scratch/knowledge-led-replies/replay/`):

1. `make worktree-setup`, then start the stack with only the chat channel swapped: `docker compose -f docker-compose.yml -f .scratch/knowledge-led-replies/replay/compose.replay.yml up -d --build postgres backend` (`LOAD_TEST_RUN=true`, `CHAT_CHANNEL_ADAPTER=load_test`, no webhook). The backend loads the real approved knowledge on start.
2. Set the reply path's models as prod runs them: `docker compose exec -T postgres sh -c 'psql -U $POSTGRES_USER -d $POSTGRES_DB' < .scratch/knowledge-led-replies/replay/models_as_prod.sql`.
3. Per pair: `sh .scratch/knowledge-led-replies/replay/run_pair.sh <planner> <composer>` (e.g. `haiku sonnet`). It sets the two models (`set_pair.sql`), seeds a fresh Admin User "Sam" (Asia/Singapore, direct) with `seed_user.py`, sends the owner's texts with `send_chat.py`, then closes the Conversation without its end steps (`close_conversation.sql`), so no unasked spend.
4. `uv run python .scratch/knowledge-led-replies/replay/report.py > .scratch/knowledge-led-replies/replay/REPLAY.md`.

What the seed holds, rebuilt from read-only prod selects (11 Dec 2026, ~22:30 SGT), no owner data copied wholesale: the Pattern "Sharp when the companion falls short"; its Formulation as it is now ("…sharp anger that demands more… With Singapore friends it may show up as quiet disappointment…", the "getting sharp or going quiet" one the issue names), status Exploring, on Rejection sensitivity, so its Understand Journey sits at Validate; and the Life Thread "Distance with a friend after Krabi trip", trimmed to what was known before 13:05. Left out: the 4 other open Understand Journeys, User Memory, earlier Conversations and Day Summaries. The texts are the owner's own, from prod `conversation_messages` (11 Dec 2026, 13:05:57–13:16:39 SGT), sent in 6 bursts: texts within a burst keep their real gaps (7–19 s); each burst waits until Zeph's replies stop (45 s quiet).

Prompts are the seed prompts on this branch (issues 01–06 merged), not prod's stored copy: prod is at 0183 and its Understand Stage Planner prompt is the owner's own rewrite, which needs the hand-merges below before it behaves like this.

Models found on prod (read-only, 11 Dec 2026, ~22:30 SGT): Understand Stage Planner **Sonnet** 5.5, reply Sonnet 5.5, so prod today is Sonnet / Sonnet. At the time of the owner's chat (13:05) the planner was Haiku 5.5 (prod `model_calls`), the grill's "today".

### Prod counts baseline (read-only, 11 Dec 2026, ~22:40 SGT; weeks start Monday in each User's time zone, both Asia/Singapore)

`uv run python -m scripts.measure_knowledge_led_replies --since 2026-11-30`, re-run after the code review (12 Dec 2026, ~00:35 SGT) with selects 1 and 2 counting only Stage Plans that got a reply. Prod is at 0183, so none of issues 01–06 are live yet. Limits: `since` is a date read in UTC, so the first week may be partial; select 4 is a rough guide (see its "Good:" line); select 5 counts Admins only.

| Measure | Owner, week of 7 Dec | The friend, week of 7 Dec | Target |
|---|---|---|---|
| Journey replies whose plan made a point from a Knowledge Item | 1 of 49 (validate 1/46, share 0/3) | 0 of 12 | most |
| Question-led Journey replies two in a row | 22 (34 of 49 asked) | 7 (11 of 12 asked) | 0 |
| Offer a perspective picked / Move Outcomes | 0 / 0 (not live) | 0 / 0 | tracked |
| Understand step verdicts at Conversation end | 1 of 5 (reached); week of 30 Nov: 1 of 1 (rejected) | 0 of 2 | every settled step |
| Fit Check picked nothing (Admins only) | 13 of 18 | not counted (not an Admin) | rare |

### Prod deploy notes: hand-merge steps from issues 01 to 04 (and 06), in order

Prod was at 0183 on 11 Dec 2026 (read-only). After deploying main:

1. **0184 (issue 01):** prod's `understand_stage_planner_prompt` is the owner's own rewrite, so the migration keeps it. Do the 12 steps under "0184" in `docs/PROMPT_EDITS_AND_DEPLOYS_GUIDE.md`, in Dashboard → Platform Settings → Understand Stage Planner prompt. Step 12 (`"asks_question"` in the answer format) matters most: without it code's "no two questions in a row" never fires.
2. **0185 (issue 02):** nothing by hand. Prod's Fit Check and Casual Planner prompts were unedited, so both reload; `knowledge_stand_out_points` is deleted.
3. **0186 (issue 03):** do the 4 steps under "0186" in the same guide, after 0184's. The Moves changes (Offer a perspective, the Mirror line, the Understand Moves list) need nothing by hand.
4. **0187 (issue 06):** nothing by hand. The Casual Planner prompt was unedited and reloads.
5. **0188 (issue 04):** nothing by hand. `journey_judging_prompt` was unedited and reloads.
6. **Models:** set the chosen pair in Dashboard → Platform Settings (Understand Stage Planner model, Response model). No code change.

### Replay results (11–12 Dec 2026, 22:45–00:17 SGT, Asia/Singapore)

Side by side, with every reply word for word, the Director's path, the Fit Check's picks, each Stage Plan's Read, aim, Moves, items and point, and cost and wait per reply: **`.scratch/knowledge-led-replies/replay/REPLAY.md`** (summary table at the top). Six runs, about $2.80 in all (reply path only; Conversation-end steps skipped by closing each Conversation by hand; no Eval run):

| Run | Cost | Per reply |
|---|---|---|
| Haiku / Sonnet (the grill's "today") | $0.24 | $0.04 |
| Sonnet / Sonnet (prod today) | $0.70 | $0.12 |
| Sonnet / Haiku | $0.57 | $0.10 |
| Haiku / Haiku | $0.09 | $0.015 |
| Haiku on high thinking effort / Sonnet (owner asked; OpenRouter `effort: "high"` patched into the worktree's container only, not committed) | $0.47 | $0.08 |
| Sonnet / Sonnet again, with a prompt line (0189) the owner then dropped | $0.76 | $0.13 |

Wait from the owner's last text to Zeph's first reply was 27–51 s in every run (means 35–39 s), most of it the reply gate's own pause for more texts; planner calls took 5–10 s on Haiku, 8–17 s on Sonnet.

### The owner's choice (12 Dec 2026)

**Sonnet / Sonnet** (Understand Stage Planner / Response Composer). Why: closest to the target at 13:11 ("Not really right or wrong, I'd say… How Aly and the others respond isn't yours to decide. How much you put in is."), a guiding open question at the end ("what changes for you day to day with Aly or the group?"), and no odd moments. Haiku planners made things up (a "reminder" story), gave Act-style to-dos, or held back ("go rest", "Sleep well", "Go wind down": late night is never a reason). High thinking effort made Haiku worse, not better. Prod already runs Sonnet / Sonnet (read-only check, 11 Dec 2026), so no settings change.

**Fix what the replay shows:** the owner asked for a prompt line so the planner names every idea its aim uses (migration 0189). The Sonnet / Sonnet re-run showed no gain, so the owner dropped it (12 Dec 2026); it is not in this branch. Bigger findings got their own issues:
- `07-question-rule-counts-unsent-plans.md` (bug, ready-for-agent): the re-run sent two question-led replies in a row (turns 1 and 2). In a burst of texts a Stage Plan is saved for each text, and the rule compared with an unsent one that asked nothing.
- `08-ideas-said-without-an-item.md` (needs-triage): the Fit Check never offered Dichotomy of control on the 13:11 text, and the planner says ideas in its aim without choosing the item. That's why "a Knowledge Item used in most Journey replies" was not met.

### Acceptance criteria: evidence

- Replay data set up by a repeatable script: "Replay setup" above and `.scratch/knowledge-led-replies/replay/` (compose override, `models_as_prod.sql`, `run_pair.sh`, `seed_user.py`, `send_chat.py` with `owner_texts.json`, `close_conversation.sql`, `report.py`).
- All four pairs replayed, side by side in one file: `REPLAY.md` (plus two extra runs).
- The owner judged and chose: Sonnet / Sonnet, reason above.
- Chosen pair's replay (Sonnet / Sonnet, first run): no two question-led replies in a row (asks at turns 1, 3, 6); no either/or with two prepared answers; the 13:11 ask answered first ("Not really right or wrong, I'd say…"). **Not met: a Knowledge Item used in most Journey replies** (plans named one in 2 of 6 turns; 4 of 6 replies said an idea's substance). The re-run also broke "no two in a row" through the bug in issue 07. Both left to issues 07 and 08, by the owner's choice.
- Prod count selects written and run once read-only: `scripts/measure_knowledge_led_replies.py` and `scripts/knowledge_led_replies_measures/` (test: `tests/test_knowledge_led_replies_measures.py`, each select is one read-only select that runs on a fresh database); baseline above, Asia/Singapore; README section "Prod measures (knowledge-led-replies)".
- No Eval run: none (the owner approved the replay spend; no `make eval`).
- Prod deploy notes: "Prod deploy notes" above, 0184 to 0188 in order.
- `/post-implement` on issues 01 to 04: all four (and 06) are archived with Status completed, criteria ticked and merge commits recorded (checked 12 Dec 2026).

### Code review (12 Dec 2026)

Standards: no hard violations. Fixed: select 4 now measures the gap from the User's own last text (it counted Zeph's messages too), and its "Good:" line names its limits (latest revision only, a reaction can also reject); select 3's `moments` renamed `picks_and_outcomes`. Kept: `scripts/measure_knowledge_led_replies.py` copies `measure_moment_to_journey.py` (only the folder and names differ). Folding both into one shared runner would touch another feature's script and test, for about 30 lines; left as is to match the surrounding style. The test keeps only the read-only-select check (CLAUDE.md "fewer, better"). The replay helpers read `.env` themselves and build one SQL string with an f-string; they are one-off tools in the issue folder, not product code.

Spec: fixed selects 1 and 2, which counted Stage Plans saved for texts superseded in a burst (the issue 07 effect). They now count only plans that got a reply, and "in a row" is per Journey in a Conversation, as the rule reads it. Baseline re-run read-only (table above). REPLAY.md now says that in a burst the last plan listed is the one the sent reply used. Noted, not changed: select 5 counts Admins only (the Fit Check's answer is kept only for them) and doesn't tell small talk from a real topic.

Checks before merge (12 Dec 2026): full suite 3850 passed (one run; main had no new commits); `uv run ruff check .`, `uv run ruff format --check .` and `uv run mypy src` pass.

## Completion

- Completed: 2026-12-12
- Commit: 0e5c54c6 (merge "Merge knowledge-led-replies issue 05: replay of the owner's 13:05 chat for each model pair…"; branch commits 022ee99a, cb92eccd, e07fdfe2)
