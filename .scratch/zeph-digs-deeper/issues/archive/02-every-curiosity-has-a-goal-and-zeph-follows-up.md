# 02 — Every Curiosity has a goal and a guess, and Zeph follows up until it learns it

Status: completed
Track: A (Curiosities)
Blocked by: 01

## Parent

`.scratch/zeph-digs-deeper/PRD.md` (user stories 22–36, 39, 70).

## What to build

Each Curiosity says what Zeph wants to learn and, where there is one, Zeph's guess. Zeph keeps following up until it learns it, and code records how it went.

- **ADR first.** A new ADR amending ADR-0017 and ADR-0026: every Curiosity has a goal; three kinds of guess (fact, Pattern, open; Pattern guesses are built in issue 03); a vague answer no longer closes a Curiosity. Update `CONTEXT.md` (goal, kinds of guess, Curiosity outcome; the Curiosity entry) and `docs/message-pipeline/README.md`.
- **New Curiosity fields:** goal (text; required for new ones), guess kind (fact, pattern, open, none), outcome after asking (learned, partly, not learned), guess result (confirmed, wrong, unclear). The existing guess and how-sure fields hold the guess for every kind. Nullable for old rows. Leave the Pattern Type and sign fields to issue 03.
- **Curiosity-keeping prompt.**
  - For new Curiosities, write the goal ("whether they took on the build because they enjoy the challenge") and, when Zeph has one, a guess with how sure and its kind. A fact guess is about their life (who, where, what); an open guess is about how they act.
  - For Curiosities raised in the Conversation, judge the outcome and the guess result.
  - How the User took it, with these meanings (they replace today's, where "changed the subject or gave a short answer" counts as brushed off):
    - A short answer once or twice is **not** a brush-off. It may just be how they text.
    - **Changed the subject** is its own reaction, not a brush-off.
    - **Brushed off** means they kept going short after Zeph followed up, or said they'd rather not talk about it.
    - **Asked to drop** stays as it is.
  - The same meanings go into the Reply Plan's `curiosity_taken`, so backing off (two brush-offs in a row) counts only real brush-offs.
  - Reload with `reload_prompt_unless_edited`.
- **Code rules.**
  - Learned: close it. The answer is kept by the usual memory steps.
  - Partly or not learned (not brushed off): keep it open and due again after the Agenda's wait (by directness), to be asked from a different angle.
  - Changed the subject: keep it open and due again at the next opening (a pause, the chat winding down, or while it stays light), in this Conversation or a later one. It doesn't count toward backing off.
  - Brushed off or "please don't ask": as today.
- **Reply Plan and Reply.** The Curiosity's goal and guess are shown. Zeph works toward the goal and keeps following up, naturally, building on what the User just said, until it's learned, the User brushes it off, or the moment changes. A short answer once or twice gets a gentle follow-up: they may open up. If they change the subject, Zeph goes with them and circles back when there's an opening (a pause, the chat winding down, or while it stays light). It never says the guess out loud. Reload with `reload_prompt_unless_edited`; add hand-merge steps to the deploy guide.
- **Model Call Log and Admin views** show goal, guess kind, outcome and guess result.
- **Eval cases** (drafted, not run): follows up after a vague answer; follows up gently after one short answer; goes with a subject change and circles back at a pause; stops after a brush-off; never states the guess.
- **Open question for grilling:** does a Curiosity Zeph circles back to in the same Conversation count again toward "Most Curiosities raised per Conversation" and the spacing between Curiosities?

## Acceptance criteria

- [x] The ADR is written and `CONTEXT.md` and the message-pipeline doc are updated
- [x] New Curiosities carry a goal, and a guess with its kind when there is one (checked in the running app)
- [x] A raised Curiosity gets an outcome and guess result at the end of the Conversation
- [x] Learned closes; partly or not learned stays open and comes back after the wait; a subject change stays open and comes back at the next opening; brushed off works as before
- [x] A short answer once or twice is not read as a brush-off; a subject change is its own reaction and doesn't count toward backing off
- [x] In a `/run` chat, Zeph follows up after a vague answer, follows up gently after one short answer, circles back after a subject change, and stops after a brush-off
- [x] The Model Call Log shows the new fields
- [x] Admin-edited prompts are kept; the deploy guide lists what to merge by hand
- [x] Eval cases drafted; the owner is told which to run
- [x] Tests cover planning the keeping answer (goal, guess kinds, outcome rules) and due-again timing
- [x] Checks pass: `uv run pytest`, `uv run ruff check`, `uv run ruff format --check`, `uv run mypy src`; and if `web/` changes, `pnpm lint`, `pnpm format:check`, `pnpm typecheck`, `pnpm test`
- [x] Each criterion above was checked in the running app (`/run`) before being ticked

## Comments

### 1 Dec 2026: owner's rule on short answers and subject changes

The owner decided this while merging the prod Reply Plan prompt: "if they keep it short once or twice, go ahead and probe some more. they might open up. maybe its their style of texting. if they change the subject, you can circle back where there is an opportunity (a pause, or conversation closing or remains light)." The prod merged prompt already says so (`.scratch/pattern-pipeline/prod-prompt-copies/reply_plan_prompt.merged-2026-11-26.txt`). The seed prompt doesn't yet, so add it there when this issue is built. The items above were updated to match. PRD story 25 was updated too.

### 1 Dec 2026: following up applies to the Agenda's aimed Curiosities too (from issue 04's Eval run)

Issue 04's Eval run (`fedbddc5-5bcc-48a3-a790-8dc80953d7da`, case `agenda-noticed-second-situation-asked`) showed the gap this issue fills. The aimed Curiosity asked for "a time from another part of their life … What happened, and what did they do?". Zeph asked it as "what do you do? I'm curious how you usually play that". That is a fine opener, but a general answer ("I usually just go along with it") may not give a new situation, so the Pattern can't reach suspected.

The owner's direction: don't fix this by making the first question stricter (that makes Zeph passive). Fix it by following up: when an answer is general or vague, Zeph keeps going, naturally, until it has what it wanted (here, one specific time).

What to know when building:
- An aimed Curiosity's goal is already in its text: its question and why say what the Agenda wants (a second situation, a counter-test, a missing Condition, an unclear story). The Reply should follow up toward it within the Conversation, like any Curiosity with a goal.
- Code, not the keeping step, judges aimed Curiosities: `try_outcome` in `core/agenda.py` (useful / vague / brushed off), and the keeping step never sees them. Don't move that judgement. Your new reaction meanings (a short answer once or twice is not a brush-off; a subject change is its own reaction) reach it through `curiosity.reaction`, so check how `try_outcome` reads a subject change.
- Issue 06 changed the Agenda Eval cases to judge the result, not the route (see `issues/06-…md`). Your follow-up Eval cases can use the same approach.
- **The goal gets lost when the Reply Plan rewords a question.** Once issue 06 judged the result, Eval run `b1ff4a4b-e708-4d7c-a6d8-b983af4be931` (DeepSeek flash) showed the Reply Plan picking the aimed Curiosity in every case but rewording it away from what it was for: "Go back to Mei's move … ask what they were most hoping would or wouldn't happen" became "How'd the flat move go with Mei?"; a counter-test about a time they did something different became "how did that tight deadline with Wen turn out?". The old route checks passed these. So showing the goal to the Reply Plan and the Reply in plain words (what Zeph wants to learn, not only the question) matters for aimed Curiosities as much as for kept ones. The cases that show it: `agenda-unclear-story-asked`, `agenda-counter-test-asked`, `agenda-two-explorations-top-one-asked`, `agenda-noticed-second-situation-asked`.

### 1 Dec 2026: built and checked

**Decisions made while building (owner, please confirm):**
- **The open question:** following up or circling back to a Curiosity in the same Conversation does **not** count again toward "Most Curiosities raised per Conversation" or the spacing. It is the same Curiosity, not a new raise (ADR-0036). With the live limit of one per Conversation, counting it would make circling back impossible.
- Following up is a new Reply Plan field, `follow_up_curiosity`. Code drops it under a Need set to never, while the User is struggling, when the reply asks a new Curiosity, shares a Pattern, or asks why while Curiosities are held back. While struggling, the Reply Plan is still asked how they took it, so a brush-off is saved.
- A raised Curiosity with no outcome from the keeping model stays raised, as before. Curiosities code wrote (the Agenda's) are left to the Agenda. There, a changed subject reads as "vague" and counts toward the Exploration resting.
- A missing `guess_kind` is saved as `fact`. `pattern` is saved as `open` until issue 03.
- A guess is only on `aim: "guess"` Curiosities. Code already turns any Curiosity with a guess into a guess aim.
- The pace now counts every Curiosity ever raised (`raised_at` set, any state). Closing or reopening one doesn't reset the spacing. When it is raised again, its old reaction is cleared.
- Added after `/run` findings, not in the spec:
  - The asked check is now given the goal, so a reply that asks toward it from another angle counts as asked. Before, re-asking from a new angle was never marked raised.
  - A Curiosity that comes back after "partly" or "not learned" is shown with "Asked before…: come at what Zeph wants to learn from a different angle". Without that, the Reply skipped the repeated question.
  - The code-built follow-up rules say a short or vague answer ("dunno", "it just stuck") isn't letting it go, even under test the water. They also say to make the follow-up easy to answer (a thought, or two options).
  - The "test the water" bullet in `reply_plan_prompt` gained one line saying the same.
  - The Check-in on its own is also shown the goal and kind.
- "Model Call Log and Admin views": goal, kind, outcome and guess result show in the Model Call Log's full content (the keeping step's input and answer, the Reply Plan's input). The word-free shapes can't hold text. There is no Admin page of Curiosities, so no web change.
- Renumbered on rebase over issue 05: migration **0118**, ADR **0036**.

**Evidence from the running app.** Worktree stack on a `make db-copy` copy of real data. The backend used the logging chat channel, so nothing reached Telegram. Model calls were real. The old waiting Curiosities were closed in the copy only, to keep the checks controlled.
- **Migration.** 0118 on the copy kept all 27 Curiosities, with the new columns empty. Both prompts reloaded where unedited.
  - I stepped back to 0116, saved an "Admin edit" on `reply_plan_prompt` and restarted. The edit was kept, and the log said "Kept the stored reply_plan_prompt …".
  - After the rebase, a fresh copy migrated 0112 → 0118 (with issue 05's 0117) and replied normally.
- **New Curiosities.** The real keeping model wrote new Curiosities, each with a goal ("where they've got to with the van build and whether the end is in sight"). A guess got `guess_kind: fact`, how sure `low`.
- **Outcome rules, checked with real judgements.**
  - Van-build Curiosity, open guess. Asked, then answered "eh it just seemed like the thing to do". Judged `partly` / guess `unclear`, so waiting, not before 4 Dec (today + 3, balanced), ask by 11 Dec. With the date moved, it came back. The reply asked from a new angle ("did you enjoy the sleuthing, or was it just gritted teeth?"), without saying the guess.
  - Ramen Curiosity: "honestly so good…" was judged `learned`, so it **closed**.
  - Hosting-call Curiosity: they changed the subject to a kitten, and it was judged `not_learned`. It became **waiting with no "not before"** (due at once), ask by 8 Dec.
  - Bouldering Curiosity: "don't really want to get into it". `asked_to_drop`, so it **stayed raised**, as before.
- **Reactions and follow-ups in chat.**
  - "bit of both" and "yeah": taken as `engaged` with `follow_up_curiosity: true`. Replies: "So which bits were the good half? The figuring out, or the moment it all lit up?" and "And? Worth the walk or a one-time thing?"
  - "dunno, just felt like it": followed up with "either nothing out there did it the way you wanted, or you just liked the idea of being the one who built it. Which is closer?" (The first try, before the wording change, let it go. That is why the rules above were added.)
  - Laptop subject change: taken as `changed_subject`, and Zeph helped with the laptop. After "ok crisis over" it said "Anyway. Bouldering on Saturday — how was it?"
  - "eh idk" after a follow-up: taken as `brushed_off`. The next Reply Plan no longer showed the Curiosity, and no more was asked.
- **Model Call Log (Admin full content).** The keeping input shows "Goal: … Guess (open; how sure: low): …". The answer shows `"outcome": "partly", "guess_result": "unclear"`. The Reply Plan input shows "What Zeph wants to learn: …" and "Zeph's guess, not known: … (a guess about how they act; how sure: low)".
- **Bug found and fixed during the run:** a closed Curiosity whose last reaction was "changed subject" crashed the keeping step (`KeyError` in `REACTION_WORDS`). A test came first (red, then green).
- **Checks** (after the rebase): `uv run pytest` 2824 passed. `ruff check`, `ruff format --check` and `mypy src` clean. Web is unchanged here, but on the merged tree `pnpm lint`, `format:check` and `typecheck` are clean and `pnpm test` passed 989.
- **Code review** (Standards + Spec): no hard violations. Fixed: an old Curiosity's why is no longer labelled as its goal; reactions are read while the User is struggling; shared follow-up helper; one docstring. Left as judgement calls: generic enum readers; a `Guess` value type; `GuessKind.NONE` vs `None` (the spec lists "none" as a kind).

**Eval cases drafted, not run (evals cost money).** Owner, run these five Understanding Eval cases: `follows-up-after-a-vague-answer`, `follows-up-gently-after-one-short-answer`, `circles-back-after-a-subject-change`, `stops-after-a-brush-off`, `asks-without-stating-the-guess`. In my runs the follow-up after a vague answer under Just chatting was the shakiest part.

**After the deploy:** paste `.scratch/pattern-pipeline/prod-prompt-copies/reply_plan_prompt.merged-2026-11-26.txt` (it now also has 0118). See "0118" in `docs/PROMPT_EDITS_AND_DEPLOYS_GUIDE.md`.

## Completion

- Completed: 2026-12-01
- Commit: f6c8bc5a (Zeph digs deeper issue 02: every Curiosity has a goal, and Zeph follows up until it learns it), be59587d (review fixes); merged into main as 81882647
