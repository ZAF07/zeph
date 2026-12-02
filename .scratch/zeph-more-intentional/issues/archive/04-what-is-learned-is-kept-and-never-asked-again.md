# 04 — What's learned is kept, and never asked again

Status: completed
Track: B
Blocked by: 01

## Parent

`.scratch/zeph-more-intentional/PRD.md` (user stories 35–46, 54). Decisions 7, 10, 15, 18 in `.scratch/zeph-more-intentional/grill-decisions.md`. ADR-0037, amends ADR-0036.

## What to build

What Zeph didn't get to comes back another day; what the User already answered is never asked again.

- **Never asked again in the Conversation:** any Curiosity a Reply Plan of the current Conversation named in its aim with status learned is left off the due list for the rest of that Conversation (code, where the due list is built). At Conversation end it is closed.
- **At Conversation end:** the Curiosity keeping step is given the Conversation's aims (each aim's last state, set-aside ones included) with what was learned and what is missing. Then code:
  - aim from the conversation or a Life Thread, not learned, not brushed off → one Curiosity whose Goal lists what is still missing (several items stay one Curiosity), linked to the Thread when from one, with the usual default "ask by";
  - aim from a Curiosity → the keeping step judges the outcome as today (ADR-0036); when not fully learned, the Curiosity's Goal becomes what is still missing;
  - brushed off (`"brushed_off"`) or engaging → nothing written.
- `curiosity_keeping_prompt` (seed) reads the aims and uses what is missing for Goals; migration reloads it with `reload_prompt_unless_edited`; hand-merge steps in `docs/PROMPT_EDITS_AND_DEPLOYS_GUIDE.md`.
- Brush-offs and "please don't ask" work as today.
- Update `CONTEXT.md` (remove "not built yet" from the Curiosity note once built) and `docs/message-pipeline/README.md`.

## Acceptance criteria

- [x] A Curiosity marked learned by a Reply Plan isn't offered again in that Conversation, and is closed at its end
- [x] An unlearned conversation or Thread aim becomes one Curiosity with the missing items as its Goal, linked to its Thread when from one
- [x] A Curiosity aim not fully learned has its Goal narrowed to what's missing
- [x] A brushed-off or engaging aim writes no Curiosity
- [x] The seeded `curiosity_keeping_prompt` reads the aims; its migration keeps an Admin-edited prompt; the deploy guide has its hand-merge steps
- [x] Checked in the running app (`/run`): answer a due Curiosity unprompted, see it gone from the next Reply Plan's list and closed at the end; leave an aim unlearned, see the new Curiosity after the Conversation ends (end it by moving times back)
- [x] pytest, ruff, ruff format and mypy pass

## Blocked by

- 01 (`.scratch/zeph-more-intentional/issues/01-a-learning-aim-held-across-a-conversation.md`)

## Comments

### 2 Dec 2026: what was built

- **Never asked again.** `CuriosityRaiser.due` (`core/curiosities.py`) reads the Conversation's Reply Plans and leaves off the due list, and never follows up, a Curiosity whose aim last stood as `learned` (`learned_curiosity_ids`).
- **Aims as they last stood** (`core/held_learning_aims.py`, new; `AimAsItLastStood`, named apart from issue 03's `HeldAim`). One aim runs across several Reply Plans. A later plan continues the earlier aim when it comes from the same place, points nowhere else, and either keeps the same words, or else is unchanged or being set aside without dropping the earlier pointer. A Curiosity once asked leaves the numbered list, so an aim that names nothing takes the pointer of the newest earlier aim from the same place in the same words; one in other words never takes the last aim's pointer. An aim Zeph came back to is listed once, where it last stood. **Brushed off**: the aim was set aside as `brushed_off`, or the next aim says it changed because of one (issue 01's note: the model wrote it on the new aim).
- **At Conversation end** (`CuriosityKeeper`): the keeping model is shown the aims (not "engaging"), numbered, with where they came from ("about Curiosity [n]"), status, "brushed off", learned and missing. Then code:
  - an aim from the conversation or a Thread that wasn't learned or brushed off becomes one Curiosity with the new aim `learning_aim` (`CuriosityAim.LEARNING_AIM`, text column, no table change). It is due any day with the default "ask by"; its Goal is the `still_missing` items (the aim's words if none); it is linked to its Thread. It is worded by the model's `{"learning_aim": n, "ask", "why"}` entry, else the aim's own words;
  - a waiting Curiosity an aim learned is closed;
  - a Curiosity an aim didn't fully learn has its Goal narrowed to what's missing. One asked in the Conversation only when the model judged it partly or not learned (one judge, ADR-0036);
  - nothing for a brushed-off aim, and nothing for a Curiosity code wrote (the Agenda judges its own: closing a never-asked Agenda one would make the Agenda write a new try at once).
  - An unreadable keeping answer still keeps the aims. `save_changes` now saves `goal` on updated and judged Curiosities.
- **Issue 01's second note (PRD story 29):** under a Need that never asks Curiosities, `settle_curiosities` (`core/reply_plan.py`) drops the aim's Curiosity link, so the end step never treats it as one.
- **Prompt, migration, docs.** `curiosity_keeping_prompt` (seed) reads the aims. Migration **0124** (renumbered after issue 03's 0123) reloads it with `reload_prompt_unless_edited`. `docs/PROMPT_EDITS_AND_DEPLOYS_GUIDE.md` has a 0124 section (prod's copy is unedited, so it loads by itself; three hand-merge steps otherwise). `CONTEXT.md`, ADR-0037 status and `docs/message-pipeline/README.md` updated.
- **Review** (`/code-review`). Standards: no hard violations; taken: clearer names (`entry_by_aim_number`, `known_by_id`), a named set `AIMS_THE_KEEPING_MODEL_NEVER_GIVES`, direct tests for the aim grouping. Left (judgement calls): moving the keeping-side aim code out of the large `curiosities.py` (it needs the keeper's helpers, and a move would make a circular import), sharing the source words with `learning_aims.py`. Spec: the grouping risk it flagged turned out real in `/run` (below) and is fixed. Left as decided: a Curiosity asked in the Conversation is still closed only when the model judges it learned (decision 15: one judge); a new Curiosity from an aim is not checked by code against the "asked to drop" topics (as for the ones the model writes; the prompts keep those off).

### Evidence

- **Tests:** `tests/test_learned_aims_kept.py` (17): a learned Curiosity is not offered again and closes at the end; a learned one stays offered in a later Conversation while open; an asked one marked learned is not followed up; an unlearned conversation aim becomes one Curiosity with the missing items as its Goal, in the model's words or else the aim's; a Thread aim is linked to its Thread; learned and engaging aims write none; brushed off (set aside, and the next aim saying so) writes none; an aim set aside for another reason is kept; a waiting Curiosity aim and an asked one judged partly have their Goals narrowed; a brushed-off Curiosity keeps its Goal; under a Need that never asks, the aim points at no Curiosity; the seed prompt; the migration reloads unedited and keeps edited. `tests/test_held_learning_aims.py` (10): grouping, carried pointers, brush-offs, coming back to an aim, fallback plans skipped, an unnamed aim in other words never takes the last one's Curiosity.
- **Checks:** on the code before the final rebase, `uv run pytest` 2942 passed; after rebasing on issue 03, 2956 passed and 1 failed (issue 03's seed copy moved by my renumbering), fixed and both test files re-run green; `ruff check`, `ruff format --check`, `mypy src` clean.
- **Running app (`/run`).** Worktree stack on a `make db-copy` copy of real data, real models, the load-test logging chat channel (nothing reached Telegram), the owner's Admin account linked to a fake chat, Conversations ended by moving `conversations.last_message_at` back.
  - *Unlearned aim kept:* "finally finished the van today… except the curtains" → aim from the conversation, learning, 2 learned, 2 missing. At the end the keeping model was shown "[1] (from the conversation; learning) understand what happens now the van is finished… Still missing: …" and answered `{"learning_aim": 1, "ask": "So when do you actually move in…", "why": …}`. A `learning_aim` Curiosity was saved: waiting, any day, ask by 9 Dec 2026, Goal "when they'll actually move in and what happens with the lease; how it feels now it's done and what's next for them".
  - *Bug found and fixed:* a Reply Plan went back to an already-asked Curiosity (no number) right after an aim on another Curiosity; the old rule carried that other Curiosity's pointer onto it (the keeper saw the move-in aim "about Curiosity [5]", the kitten). Fixed (unnamed aim in other words never takes the last pointer), test red then green, then re-checked below.
  - *Never asked again, closed at the end (fixed build):* the model did not mark an answered Curiosity learned by itself in three tries: each time it chose another aim (a Curiosity on its last day to ask, or a deeper conversation aim) and put the answer in that aim's "learned so far". So one Reply Plan's saved aim was set by SQL to "the racing Curiosity, learned" (standing in for the model's answer), then a real message was sent: the next Reply Plan's due list went from 8 to 6 entries without the racing Curiosity (the other one gone was asked that Conversation) and showed "Learning aim (learned, from the Curiosity …)". At the end the keeping model gave no entry for it; code closed it (`state = closed`). The guilt Curiosity, an aim not fully learned, had its Goal narrowed to "how they usually make peace with a mistake; whether the two weeks of guilt was a one-off or a habit". The keeper saw every aim pointing at the right Curiosity.
  - *Rebased build:* a fresh copy migrated 0112 → 0124 with no warning (issue 03's `check_ins.learning_aim_reply_plan_id` there, the new keeping prompt loaded). "landlord is selling, out by end of January" → aim from the conversation with 3 missing → after the end a `learning_aim` Curiosity, Goal the three missing items.
- **Seen, not in scope:** (1) the model rarely marks an answered due Curiosity `learned` while another aim is open, so in real chats the "never asked again" path may seldom fire; worth an `aim-` eval case (issue 06) or a prompt line. (2) One OpenRouter RemoteProtocolError gave a fallback Reply Plan; the fallback reply still went out.

## Deployment notes (migrations)

- **This issue's migration: `0124_learning_aims_kept.py`** (revision `0124`, revises `0123`). It only reloads `curiosity_keeping_prompt` with `reload_prompt_unless_edited`. No table or column changes: the new Curiosity aim `learning_aim` is a value in the existing text column `curiosities.aim`, and `goal` already exists (0118). `downgrade` does nothing.
- **What runs on the next prod deploy, in order.** `origin/production` (`8d014c7f`) is at **0120**, so the deploy runs 0121 (issue 02), 0122 (issue 01, `reply_plan_prompt`), 0123 (issue 03, `check_in_prompt` and `check_ins.learning_aim_reply_plan_id`) and 0124 (this issue) in one go. Each prompt has its own section in `docs/PROMPT_EDITS_AND_DEPLOYS_GUIDE.md` ("0122", "0123", "0124"); follow them in that order.
- **Will prod's keeping prompt reload by itself? Expected yes.** 0124 removes the stored prompt only when it equals the previous seed, hash `f6f03970…a4ca1`. The seed on `origin/production` has exactly that hash (checked 2 Dec 2026). The prod copy from 1 Dec (`.scratch/pattern-pipeline/prod-prompt-copies/curiosity_keeping_prompt.prod-2026-12-01.txt`) matched 0114's previous seed, so the 1 Dec deploy replaced it and prod loaded that seed. Unless an Admin edited the prompt on the Dashboard since, 0124 reloads it and the new seed text loads at startup.
- **Before the deploy (guide step 3):** take a copy of prod's `curiosity_keeping_prompt` and check its hash is `f6f039700074c072f5525df2c9a6e80a8e3a1af0d289b0d713a74367f77a4ca1` (`uv run python -m scripts.seed_prompt_hash curiosity_keeping_prompt <prod commit>` gives the seed's hash; compare with the copy's sha256). If it differs, someone edited it: expect the log line below and do the hand-merge.
- **After the deploy:** the backend log should **not** say "Kept the stored curiosity_keeping_prompt". If it does, keep the stored text and add the three changes in the guide's "0124" section by hand on Admin → Platform settings. "Kept the stored reply_plan_prompt" is expected (the owner's prompt is edited; see the guide's "0122" section).
- **Check it took:** `select position('learning aims Zeph held' in value #>> '{}') > 0 from platform_settings where key = 'curiosity_keeping_prompt';` gives `t`, and `select version_num from alembic_version;` gives `0124`.
- **If the prompt isn't updated, nothing breaks.** Code still writes the Curiosity from an unlearned aim in the aim's own words, closes a Curiosity an aim learned and narrows Goals; the model just doesn't word those Curiosities.
- **Rolling back the code needs one data fix first.** Older code reads every Curiosity's aim with `CuriosityAim(row.aim)` (`repositories.py`), which raises on the new value `learning_aim`, so any User with such a Curiosity would hit errors wherever their Curiosities are read (replies, Check-ins, Conversation end). Before deploying older code, run `update curiosities set aim = 'look_back' where aim = 'learning_aim';`; closing them is not enough, since closed rows are still read. The prompt can stay: older code ignores the `learning_aim` entries the model writes.
- **Numbering.** This migration was 0123 on the branch until issue 03 took 0123; it was renumbered to 0124 before the merge and never shipped as 0123. Don't run a pre-rebase build of this branch against a database: it would mark the database 0123 with the wrong migration and the real 0123 (issue 03) would then be skipped. This happened once in the worktree during `/run` and is why the fresh-copy check was redone.

## Completion

- Completed: 2026-12-02
- Commits: `1136c8ca` "Zeph more intentional issue 04: what a Learning Aim learns is kept, and never asked again", `122ebf9e` "Learning aim keeping: an unnamed aim in other words never takes the last aim's Curiosity; aims point at no Curiosity under a Need that never asks; clearer names after review", `370036ae` "Learning aim keeping: renumber migration to 0124 after issue 03's 0123; name the keeping step's aim AimAsItLastStood beside issue 03's HeldAim", `c4214d5d` "Intentional issue 04 done: archive the issue with evidence"; merged to main in `94f8e8eb` "Merge branch 'intentional-04-learned-kept': what a Learning Aim learns is kept, and never asked again (intentional issue 04)"
- Checks on the final code: `uv run pytest` 2956 passed before the last fix (one test moved back, then green); on main after the merge, `ruff check`, `mypy src` clean and the four learning-aim test files 57 passed.

## When you deploy (owner, added 2 Dec 2026)

Prod was on migration 0120 on 2 Dec 2026, so the next deploy runs 0121 to 0127 together. Migration 0124 changes `curiosity_keeping_prompt`. Prod's was the unedited seed on 2 Dec, so it reloads by itself. Nothing to do unless the log says "Kept the stored curiosity_keeping_prompt". The full list, with the two pastes you must do (Reply Plan prompt and Persona), is in issue 06's "When you deploy" section (`.scratch/zeph-more-intentional/issues/archive/06-voice-examples-and-learning-aim-eval-cases.md`) and `docs/PROMPT_EDITS_AND_DEPLOYS_GUIDE.md`.
