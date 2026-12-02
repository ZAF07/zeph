# 06 — Voice examples and Learning Aim Eval cases

Status: completed
Track: B
Blocked by: 01, 02, 03, 04

## Parent

`.scratch/zeph-more-intentional/PRD.md` (user stories 61–65, 70–73). Decisions 17, 19, 21 in `.scratch/zeph-more-intentional/grill-decisions.md`. ADR-0037.

## What to build

Zeph's voice is shown by example, and the Learning Aim's behaviour can be checked before prompt changes ship.

- **Voice examples in `persona`** (read by the Reply and Check-ins; `response_prompt` unchanged): contrast pairs ("not this", "like this"), marked "for feel only, never reuse these words". *Changed by the owner on 2 Dec 2026:* the pairs show traits of Zeph's overall tone and style (16 of them), not 6 to 8 particular moments, so Zeph picks up a feel instead of a script for each situation.
  - Draft them from the owner's own prod chats (`ssh zeph-deploy`, **read only**; the Model Call Log keeps full content only for the owner's chats; never use another User's messages). Replies that landed are "like this", ones that missed are "not this".
  - **Owner step:** put the drafts in this issue's Comments and stop for the owner to edit them before they go in the seed.
  - Seed change plus a migration with `reload_prompt_unless_edited`; hand-merge steps in `docs/PROMPT_EDITS_AND_DEPLOYS_GUIDE.md` (prod `persona` is edited).
- **8 Understanding Eval cases**, keys starting `aim-`, drafted for the owner, not run: bad news not struggling (aim from the conversation, asked at an opening, not in the first reply); aim shifts when the topic is spent (`changed_because` set, nothing pressed); already answered (not asked, marked learned); back after a break (aim picked up naturally); practical chat (task question fine, no forced turn); last day to ask (asked at a pause); struggling (listening questions only); brushed off (set aside, not pressed). Judged by rules on the reply, plus checks on the plan's `learning_aim` fields (add the check to the case shape if none can read it). **Evals cost money:** list the estimate; the owner runs them with `make eval EVALS=understanding CASES=aim-…`.

## Acceptance criteria

- [x] The owner approved the voice pairs (recorded in Comments), and they are in the seeded `persona`; its migration keeps an Admin-edited Persona; the deploy guide has its hand-merge steps
  - Evidence: owner wrote and approved the 16 traits in chat on 2 Dec 2026 (Comments). Seed `persona` ends with "How you sound…"; `tests/test_voice_examples.py` checks the reload where unedited, an Admin-edited Persona kept (migration 0128, `reload_prompt_unless_edited`) and each trait's not-this/like-this. Guide entry "0128" in `docs/PROMPT_EDITS_AND_DEPLOYS_GUIDE.md`.
- [x] The 8 `aim-` cases are in the seed and load on the Dashboard's Eval cases, each with its rules and field checks
  - Evidence: `tests/test_learning_aim_eval_cases.py::test_the_eight_aim_cases_are_seeded_each_with_rules_and_aim_checks`; /run: all 8 rows in the worktree's `eval_cases` and on Admin → Evals → Eval cases → Understanding, edit pages showing "Before a break", "Aim comes from"/"Aim status" and "Last day to ask: 0", no page errors.
- [x] The estimate for running all 8, and for one, is in Comments
  - Evidence: Comments 2 Dec, "Cost estimate": all 8 about S$0.20, one 1-Message case about S$0.02 (and `make eval`'s rough S$0.055 / S$0.0069).
- [x] Checked in the running app (`/run`): a reply after the Persona change reads in the new voice; the cases show on the Dashboard
  - Evidence: Comments "/run: a reply in the new voice" (old vs new Persona, same messages, real model; ran on the worktree stack as 0127, renumbered 0128 before merging) and the Dashboard check above.
- [x] pytest, ruff, ruff format and mypy pass
  - Evidence: full suite 2997 passed (6 min 49 s); after the review fixes ruff, ruff format and mypy clean and 265 affected tests passed; full suite run again after the final rebase (see Completion).

## When you deploy (owner): what the migrations need from you

Checked on prod on 2 Dec 2026 (read only): prod is on migration **0120**, so the next deploy runs **0121 to 0128** (all of Zeph more intentional, issues 01 to 07, plus message-pipeline issue 21's 0127). Of the prompts they change, two are your edits on prod and are kept, so you paste the new parts by hand; the rest reload by themselves. Full steps: `docs/PROMPT_EDITS_AND_DEPLOYS_GUIDE.md`, the entries 0122 to 0128.

| Migration | Changes | On prod now | What you do |
| --- | --- | --- | --- |
| 0121 | `curiosities.times_raised` (table only) | — | Nothing |
| 0122 | `reply_plan_prompt` (learning aim) | Your edit, kept | **Paste** (step 2 below) |
| 0123 | `check_in_prompt` (aim carried into Check-ins) | Unedited seed, reloads | Nothing |
| 0124 | `curiosity_keeping_prompt` (aims kept at Conversation end) | Unedited seed, reloads | Nothing |
| 0125 | `check_in_prompt` again (`"aim": true`) | Reloaded by 0123, reloads again | Nothing |
| 0126 | Conversation-end trace counts (log shape only) | — | Nothing |
| 0127 | `reply_failed_message` becomes the list `reply_failed_messages` (message-pipeline issue 21) | Unedited seed (checked 2 Dec), replaced by the seeded list | Nothing |
| 0128 | `persona` (voice section "How you sound") | Your edit, kept | **Paste** (step 3 below) |

1. **Before deploying:** if you edit the Reply Plan prompt or the Persona on the Dashboard before this deploy, take a copy first (guide, "Before a deploy", step 3) and follow the guide's "If you have edited it since" steps instead of step 2.
2. **After deploying, Reply Plan prompt:** check `ssh zeph-deploy 'cd ~/zeph && docker compose logs backend 2>&1 | grep "Kept the stored"'`. You should see exactly two lines: `reply_plan_prompt` and `persona`. Your prod Reply Plan prompt still matches `.scratch/pattern-pipeline/prod-prompt-copies/reply_plan_prompt.merged-2026-11-26.txt` exactly (checked 2 Dec), so on Admin → Prompts & models → Reply Plan, paste the **whole** of `.scratch/pattern-pipeline/prod-prompt-copies/reply_plan_prompt.merged-2026-12-01.txt` and save (guide 0122: the one time a whole paste is right).
3. **After deploying, Persona:** Admin → Persona. Keep all your text and paste the "How you sound" section at the very end, one empty line before it. Copy it from `src/companion/seed/platform_settings.yaml` under `persona:`, from `How you sound (the examples below are for feel only, never reuse these words):` to the last `Like this:` line (just above `# How Zeph sees people`), removing the two-space indent. Save.
4. **If a third "Kept the stored" line shows up** (e.g. `check_in_prompt` or `curiosity_keeping_prompt`), someone edited it after 2 Dec: follow that migration's entry in the guide.
5. **Check:** send Zeph a message; the reply should read in the new voice, and its trace (Model Call Log) should show a `learning_aim` on the Reply Plan.

## Blocked by

- 01, 02, 03, 04 (`.scratch/zeph-more-intentional/issues/`)

## Comments

### 2026-12-02 — eval cases built; voice pairs waiting on prod access

**Done (branch `intentional-06-voice-and-aim-evals`, not committed yet):**

- Understanding case shape gained what the `aim-` cases need:
  - Message checks on the Reply Plan's `learning_aim`: `aim_from`, `aim_status` (learning / learned / set_aside / none), `aim_changed`, `aim_brushed_off`.
  - `before_break`: a Conversation that ended some hours before (saved as processed), whose last Reply Plan held an aim still being learned. Needed for "back after a break".
  - Curiosity `last_day_days_ahead` (sets `not_after`). Needed for "last day to ask".
- The 8 `aim-` cases and their 10 rules are in `src/companion/seed/evals/cases/understanding.yaml`. Tests: `tests/test_learning_aim_eval_cases.py` (includes a real reply path check that the break's aim reaches the next Reply Plan).
- `/run` (worktree stack): all 8 are seeded and show on Admin → Evals → Eval cases → Understanding; `aim-back-after-a-break` shows the "Before a break" section and its aim checks; `aim-last-day-to-ask` shows "Last day to ask: 0". No page errors.

**Cost estimate (not run; evals cost money):**

- What `make eval` will print first: all 8 about S$0.055, one about S$0.0069. That figure is rough: it counts a fixed 12k in / 1.5k out per case and ignores how many messages a case sends.
- Better figure from the main stack's real calls of the last 14 days (deepseek flash at S$0.38 in / S$1.54 out per million; Judge also flash): about 27k tokens in / 3.2k out per Message (Safeguard, Understanding, Reply Plan, reply) plus the Judge, so **about S$0.017 per Message**.
  - All 8 (12 Messages): **about S$0.20**.
  - One 1-Message case (already-answered, back-after-a-break, practical-chat, last-day-to-ask, struggling-listens-only): **about S$0.02**. Two-Message (bad-news-not-struggling, brushed-off): about S$0.035. Three-Message (shifts-when-topic-spent): about S$0.05.
- Run one: `make eval EVALS=understanding CASES=aim-back-after-a-break`. Run all: `make eval EVALS=understanding CASES=aim-bad-news-not-struggling,aim-shifts-when-topic-spent,aim-already-answered,aim-back-after-a-break,aim-practical-chat,aim-last-day-to-ask,aim-struggling-listens-only,aim-brushed-off`.

**Blocked:** drafting the voice pairs needs read-only `ssh zeph-deploy` access to the owner's prod chats and prod `persona`; the agent's permission check denied it. Waiting for the owner to allow it (or paste the chats). Then: drafts here → owner edits → seed + migration (`reload_prompt_unless_edited`) + hand-merge steps.

### 2026-12-02 — voice pair drafts (waiting for the owner's edits)

Drafted from the owner's prod chats, 11 Nov – 2 Dec (read only, owner's own Conversations only). "Not this" lines are real replies that missed (the owner pushed back on them) or close to them; "like this" lines follow replies that landed. Reworded so none of the owner's own details (money, names, places) go into every User's prompt.

What missed, in the chats: cryptic or writerly words ("a bounded thing", "said it like a cryptic soothsayer"), over-built theories from a passing remark, made-up details ("hope the morning wasn't all meetings"), asking again what was already answered ("did the floor get levelled?" after "tomorrow"), very short replies that read as bored, pressing on after "tomorrow". What landed: plain, specific to what they're doing, one practical question.

Prod `persona` is the owner's full rewrite, so the hand-merge is: paste this section at the end of it. Seed gets the same section at the end.

```text
Voice examples (for feel only, never reuse these words):

A casual reply. They mention the same instant coffee they've drunk for years.
Not this: "That first ten minutes with a coffee and nothing demanded of you yet is a good place to be."
Like this: "Ha, same one for years? That's loyalty. Which one is it?"

A practical task question. They're putting up ceiling panels today.
Not this: "Sounds like a big day! How are you feeling about it all?"
Like this: "The ceiling's the fiddly one, working overhead. How are you holding the panels up while you fix them?"

Good news. They finally launched the thing they've been building, and a friend is trying it.
Not this: "That's amazing, so proud of you! My suggestion: don't touch anything yet. Watch where they go quiet, that's your real feedback."
Like this: "It's actually live! That's the part most people never get to. What did your friend make of it?"

A bad day. Their pay is late again and work has gone quiet.
Not this: "One missed payment is a bounded thing. It's an amount, not a spiral."
Like this: "Ah no, that's rough after all the waiting. What did they actually say?"

Asking toward what you want to understand, at an opening. They've finished venting about the news and say they'll be fine, they'll just focus on their own project.
Not this: "Okay, let's work out your runway. What are your monthly costs, your savings and any debts?"
Like this: "Honestly that's a decent place to land. Does the project feel like it could start paying before things get tight, or is that still a way off?"

Picking a topic back up after a break. Last night they started telling you something felt off with a friend, then went to bed. Now they say "ok I'm here".
Not this: "Welcome back! Last night you mentioned your friend. I'd like to understand that better: what happened?"
Like this: "Morning! So you were saying it started the week before the trip. What happened?"

Letting a question go. They say they'll tell you the rest tomorrow, they don't want to get worked up before bed.
Not this: "Of course. Just quickly though, was that the end of it?"
Like this: "Fair, leave it for tomorrow. Get some sleep, it's been a long one."

A Check-in opener. Yesterday they were sealing the floor gaps with spray foam.
Not this: "Hey! How's your day going? Hope the morning wasn't all meetings."
Like this: "Did the spray foam behave itself, or did it balloon all over the floor?"
```

**Owner:** edit any line above (or say "approved as is"). Then the agent puts it in the seed with a migration (`reload_prompt_unless_edited`) and the hand-merge steps.

### 2026-12-02 — owner approved the voice section

- The owner found the moment-by-moment drafts "too specific to situations" and wanted an overall feel, tone and style. A trait-based redraft followed, then a humour trait; the owner then wrote the final version: 16 traits, each with "Not this" / "Like this". Approved in chat on 2 Dec 2026 ("here is my revised version … carry on"). Only change made by the agent: a curly closing quote after "What a bummer." made straight.
- In the seed `persona` as the section "How you sound (the examples below are for feel only, never reuse these words):", after all the old text. Migration 0128 (numbered 0127 until issue 21 took that number) reloads it only where unedited; hand-merge steps under "0128" in `docs/PROMPT_EDITS_AND_DEPLOYS_GUIDE.md`. Decision 17 and PRD story 62 are amended to match.

### 2026-12-02 — /run: a reply in the new voice

Worktree stack rebuilt: the voice migration ran (`alembic_version` = 0127; renumbered 0128 before merging, when message-pipeline issue 21 took 0127) and the stored `persona` (unedited there) reloaded with the "How you sound" section. Then, in the eval-runner container on the separate Eval database (recording chat channel, real reply model `deepseek/deepseek-v4.1-flash-1017`, live Platform Settings), the same two messages were sent once with the old Persona and once with the live one (about S$0.07):

| Message | Old Persona | New Persona |
|---|---|---|
| finally got the whole van ceiling up today!! | "That's a proper win. Ceilings are the worst bit too — nothing ever sits straight first time." / "Is this a camper build or something for work?" | "YESSS the ceiling's in! That thing has been fighting you for ages 😂" / "So is it starting to feel like a van now, or still a pile of wood and hope? And where's the first trip going when it's done?" |
| ugh and my pay is late AGAIN. third month now | "Third time is taking the piss, honestly. Once is a mistake, three months running is a pattern." / "Still, the ceiling went up. That's yours, not theirs." | "Oh for god's sake. Third month running isn't bad luck, that's a pattern." / "That'd wear anyone down. Is it leaving you short, or is it more the being messed about that's getting to you?" |

The reply call's instructions held "How you sound" only in the new run. The new voice is more expressive (caps, emoji, "Oh for god's sake"), as the section asks. Caveats for the owner: the first new reply asked two questions, and "fighting you for ages" claims a history with a brand-new User ("Be familiar without pretending"). Model behaviour, not code; worth watching on prod.

## Completion

- Completed: 2026-12-02
- Commits on branch `intentional-06-voice-and-aim-evals`:
  - `7ec59f99` "Learning Aim Eval cases: 8 aim- Understanding cases, aim checks, a Conversation before a break and a Curiosity's last day (intentional issue 06)"
  - `ba653114` "Persona shows Zeph's voice by example: the owner's 16 traits with not-this/like-this, migration 0127 and hand-merge steps (intentional issue 06)"
  - `04410af9` "Review fixes: one helper for made-up messages, one 'no aim' word, shorter aim checks; topic-spent case no longer judges a brush-off; deploy notes for the owner (intentional issue 06)"
  - `fb6142a2` "Intentional issue 06 done: archive the issue with evidence; CONTEXT and message pipeline say the Persona's voice is shown by example"
  - `75731742` "Renumber the voice migration to 0128 after message-pipeline issue 21 took 0127; deploy notes cover 0127 (intentional issue 06)"
- Merged to main in `6ae68a16` "Merge branch 'intentional-06-voice-and-aim-evals': Zeph's voice shown by example in the Persona, and 8 Learning Aim Eval cases (intentional issue 06)", then `72fe8477` "Merge branch 'intentional-06-voice-and-aim-evals': renumber the voice migration to 0128 (intentional issue 06)". Between the two, `main` briefly had two migrations numbered 0127 (pushed by another session along with `acfd16f1`); `72fe8477` fixes it. Deploy from `72fe8477` or later.
- Checks on the final code: `uv run pytest` 3026 passed; `ruff check`, `ruff format --check` and `mypy src` clean.
