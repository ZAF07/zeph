# 03 — The aim carries over a break and into Check-ins

Status: completed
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

- [x] The first Reply Plan after a quiet gap is shown the previous Conversation's last aim, learned and missing; not once that Conversation is out of Recent Messages
- [x] The Check-in model is shown the last unfinished aim, and not one brushed off or engaging
- [x] A reply to a Check-in that carried an aim starts a Conversation whose first Reply Plan is shown that aim
- [x] The seeded `check_in_prompt` has the new line; its migration keeps an Admin-edited prompt; the deploy guide has its hand-merge steps
- [x] Checked in the running app (`/run`): an aim set, the Conversation ended by moving times back (not waiting), the next message's Reply Plan shows the carried aim; a Check-in made due the same way is shown it
- [x] pytest, ruff, ruff format and mypy pass

## Blocked by

- 01 (`.scratch/zeph-more-intentional/issues/01-a-learning-aim-held-across-a-conversation.md`)

## Comments

### 2 Dec 2026: what was built

- **Over a break.** `ReplyPlanner` reads the previous Conversation among the Recent Messages once (`_previous_conversation_plans`). It shows where it was when it ended, then its last aim: "Your last learning aim in the previous Conversation: Learning aim (…): …. Learned so far: …. Still missing: …." The aim is the **last** Reply Plan's (`last_held_aim` in `core/learning_aims.py`). If that plan holds none, nothing carries, so an aim dropped since never comes back (changed after review). The quiet gap is unchanged.
- **Into Check-ins.** `CheckInService._unfinished_aim` takes the last Conversation's last aim when `is_worth_picking_back_up`: learning or set aside, not `brushed_off`, not from engaging. The Check-in's input shows it under "What you were trying to understand about them when you last talked, not finished yet:" and says to add `"aim": true` when the message opens with it. Only then does the Check-in save the link, `check_ins.learning_aim_reply_plan_id`. `check_in_prompt` has one new paragraph (a follow-up or "something I've been wondering" may open with it; never say what Zeph wants to learn).
- **The reply picks it up.** `claim_reply` now also saves the Conversation the User replied in (`check_ins.replied_in_conversation_id`), so no matching on times is needed. The first Reply Plan of that Conversation is shown "The Check-in they are replying to opened with this aim, to pick back up: …". It is shown **in place of** the previous Conversation's aim, because both come from the same last Conversation and would repeat.
- **Migration 0123** adds the two link columns (the reply link indexed) and reloads `check_in_prompt` with `reload_prompt_unless_edited`. The deploy guide has a 0123 section with the paragraph to paste. CONTEXT.md (Check-in and Learning Aim notes), `docs/message-pipeline/README.md` and ADR-0037's status are updated.
- **Not changed on purpose:** no new Check-in Kind; frequency, quiet hours, the weekly Curiosity Check-in cap and "never when struggling" are untouched. `reply_plan_prompt` is not touched: issue 01 wrote its "previous aim picked back up" and "ok back / where were we" rules already.

### Review (`/code-review`)

- **Standards:** no hard violations. Taken: `is_unfinished` renamed `is_worth_picking_back_up`; named values instead of inline conditionals in the Reply Plan call. Left as judgement calls: the rendered-text-plus-flag pair in `check_ins.py` (matches how Curiosities and Patterns are passed there); the long `describe_message_for_reply_plan` argument list (an existing pattern).
- **Spec:** nothing missing. Taken: only the last Reply Plan's aim carries, as the spec says. Noted, kept: the extra `replied_in_conversation_id` column and `claim_reply` argument (the spec allows "any new link column"); the Check-in aim shown in place of the break aim. Watched in `/run`: whether the model writes `"aim": true`, which appears only in the Check-in's input, not in the prompt's JSON shape. It did on the second try (below).

### Evidence

- **Tests** (`tests/test_learning_aim_carry_over.py`, 15):
  - After a break, the first Reply Plan sees the previous aim, with what was learned and what is missing.
  - The aim is not shown once that Conversation is out of Recent Messages.
  - An aim the last Reply Plan dropped is not carried.
  - The Check-in model is shown a learning or a set-aside aim, but not a brushed-off, engaging or learned one; for those, no link is saved.
  - `"aim": true` links the aim, and the reply's first Reply Plan sees it as the aim to pick back up, without the break line; the second Reply Plan doesn't get the Check-in line.
  - `"aim"` set to false, null or "yes" links nothing.
  - The seeded prompt has the new line.
  - Migration 0123 reloads an unedited `check_in_prompt` and keeps an edited one (old seed saved in `tests/seed_prompts_before_0123/`).
- **Checks on the final rebased code:** `uv run ruff check src tests` all passed; `ruff format --check` 506 files already formatted; `uv run mypy src` no issues in 296 files; `uv run pytest` **2930 passed** (7 min 26 s).
- **Running app (`/run`).** Worktree stack on a `make db-copy` copy of real data, real models (DeepSeek, a few cents), the logging chat channel (nothing reached Telegram). The owner's Admin account was linked to a fake chat (990001); updates were posted to the worktree's `/telegram/webhook`.
  - Migration: the copy went to 0123; both columns exist; the unedited local `check_in_prompt` loaded the new paragraph.
  - Conversation 1: "rent goes up 25% from january. kinda freaking out", then "maybe 2 months of buffer saved". Both Reply Plans held an aim from the conversation, status learning; learned went from 2 to 3 items and missing went from 4 to 3.
  - The Conversation ended by moving `conversations.last_message_at` and `conversation_messages.sent_at` back 20 minutes (no waiting).
  - Then "ok back. sorry had a call. where were we". The Model Call Log shows this Reply Plan was given "Your last learning aim in the previous Conversation: Learning aim (learning, from the conversation): understand what the rent rise means for them: … Learned so far: Landlord told them rent goes up 25% from January; … Still missing: Whether the two months assumes the new rent or the old one; …".
  - It kept the aim (learned 4), and its guidance was to recap and re-ask the open question. Zeph replied: "No apology needed. Where we left off: the rent goes up 25% from January, you've got about two months of savings…" and "The one thing still open: are those two months counted against the new rent, or against what you're paying now?"
  - Check-in: the second Conversation was ended the same way. The owner was unpaused, `check_in_next_due_at` moved into the past, outside quiet hours. The Check-in model's logged input held "What you were trying to understand about them when you last talked, not finished yet: Learning aim (learning, …): understand what the rent rise means for them … If your message opens with it, also add "aim": true to your answer." It skipped (just past midnight, they had just talked).
  - Reply leg: on the copy, times were moved back 10 hours and the owner's time zone set to Europe/London. The first send was "A present-moment pause" with no `aim` (no link). The next one, made due the same way, was "A follow-up": "Did the daylight make the rent maths any less grim, or is it still rattling around your head?", with `learning_aim_reply_plan_id` set.
  - The reply "a bit less grim. the 2 months was at the old rent though so its more like 6 weeks" marked the Check-in replied, with `replied_in_conversation_id` = the new Conversation. Its first Reply Plan was given "The Check-in they are replying to opened with this aim, to pick back up: Learning aim (…)" and not the break line. Its aim added "at the new rent it's closer to six weeks" to learned.
- **Seen, not in scope:** the model wrote `"aim": true` on one of two sends. If prod shows it seldom does, add `"aim": true` to the prompt's JSON shape (a small seed change plus hand-merge).

## Deployment notes (migrations)

- **Where prod is:** `origin/production` is at migration **0120** (checked 2 Dec 2026). The next deploy of main runs **0121 → 0122 → 0123 → 0124 → 0125** in that order, by itself when the backend starts (`companion.prestart`), before the seed files load. Nothing to run by hand.
- **0123 (issue 03), schema:** adds two nullable columns to `check_ins`: `learning_aim_reply_plan_id` (FK `reply_plans`, ON DELETE SET NULL) and `replied_in_conversation_id` (FK `conversations`, ON DELETE SET NULL), plus the index `ix_check_ins_replied_in_conversation_id`. Nullable columns with no default are instant in Postgres. The index is a plain `CREATE INDEX`, which blocks writes to `check_ins` while it builds; that table is small (one row per Check-in decision), so this takes well under a second. No backfill: older Check-ins keep both links empty, so no data changes and the friend testing loses nothing.
- **0123 and 0125, `check_in_prompt`:** both reload it with `reload_prompt_unless_edited`.
  - **If prod's `check_in_prompt` was never edited** ("Using the starting values" on the Dashboard): 0123 removes the stored text, 0125 finds nothing stored and leaves it, and the seed then loads the final text (0123's paragraph and 0125's send shape). One deploy is enough; there are no warnings for it.
  - **If it was edited:** both migrations keep it, so the log has **two** "Kept the stored check_in_prompt" lines (one each). Before deploying, take a copy (`docs/PROMPT_EDITS_AND_DEPLOYS_GUIDE.md`, step 3). After it, add by hand, in this order: the 0123 paragraph (guide section "0123"), then the three 0125 lines right after the "To send:" line (guide section "0125").
  - Whether prod's copy is edited isn't known here (no copy is in `.scratch/pattern-pipeline/prod-prompt-copies/`); check the Dashboard before deploying.
- **Other prompts in the same deploy:** 0122 reloads `reply_plan_prompt` (prod's is edited: follow the guide's 0122 section) and 0124 reloads `curiosity_keeping_prompt` (prod's copy is unedited, so it loads by itself). 0121 (issue 02) changes no prompt: it adds `curiosities.times_raised` and sets it to 1 for Curiosities already raised.
- **After the deploy, check:**
  - `docker compose logs backend | grep "Kept the stored"` to see which prompts need merging by hand;
  - `select version_num from alembic_version` shows `0125`;
  - `\d check_ins` lists `learning_aim_reply_plan_id` and `replied_in_conversation_id`.
- **Rolling back:** deployed code reads the new `check_ins` columns, so don't downgrade the database below 0123 while this code runs. Rolling back to older code is safe without touching the database: older code ignores the two columns. `downgrade()` of 0123 drops both columns (only the links are lost); 0125's and 0123's downgrades leave the prompt as it is.
- Follow-up: issue 07 (0125) changed `check_in_prompt` again after this issue merged; both ship in the same deploy.

## Completion

- Completed: 2026-12-02
- Commits: `cb98a9d5` "Zeph more intentional issue 03: the learning aim carries over a break and into Check-ins", `10b5d962` "Learning aim carry-over: only the last Reply Plan's aim carries; clearer names after review", `40712937` "Intentional issue 03 done: archive the issue with evidence"; merged to main in `715f803a` "Merge branch 'intentional-03-aim-carries-over': the learning aim carries over a break and into Check-ins (intentional issue 03)"
- Checks on the final code: `uv run pytest` 2930 passed; `ruff check`, `ruff format --check` and `mypy src` clean.

## When you deploy (owner, added 2 Dec 2026)

Prod was on migration 0120 on 2 Dec 2026, so the next deploy runs 0121 to 0128 together. Migration 0123 changes `check_in_prompt`. Prod's was the unedited seed on 2 Dec, so it reloads by itself. Nothing to do unless the log says "Kept the stored check_in_prompt". The full list, with the two pastes you must do (Reply Plan prompt and Persona), is in issue 06's "When you deploy" section (`.scratch/zeph-more-intentional/issues/archive/06-voice-examples-and-learning-aim-eval-cases.md`) and `docs/PROMPT_EDITS_AND_DEPLOYS_GUIDE.md`.
