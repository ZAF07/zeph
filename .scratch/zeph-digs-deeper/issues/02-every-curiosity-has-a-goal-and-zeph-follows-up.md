# 02 — Every Curiosity has a goal and a guess, and Zeph follows up until it learns it

Status: ready-for-agent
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

- [ ] The ADR is written and `CONTEXT.md` and the message-pipeline doc are updated
- [ ] New Curiosities carry a goal, and a guess with its kind when there is one (checked in the running app)
- [ ] A raised Curiosity gets an outcome and guess result at the end of the Conversation
- [ ] Learned closes; partly or not learned stays open and comes back after the wait; a subject change stays open and comes back at the next opening; brushed off works as before
- [ ] A short answer once or twice is not read as a brush-off; a subject change is its own reaction and doesn't count toward backing off
- [ ] In a `/run` chat, Zeph follows up after a vague answer, follows up gently after one short answer, circles back after a subject change, and stops after a brush-off
- [ ] The Model Call Log shows the new fields
- [ ] Admin-edited prompts are kept; the deploy guide lists what to merge by hand
- [ ] Eval cases drafted; the owner is told which to run
- [ ] Tests cover planning the keeping answer (goal, guess kinds, outcome rules) and due-again timing
- [ ] Checks pass: `uv run pytest`, `uv run ruff check`, `uv run ruff format --check`, `uv run mypy src`; and if `web/` changes, `pnpm lint`, `pnpm format:check`, `pnpm typecheck`, `pnpm test`
- [ ] Each criterion above was checked in the running app (`/run`) before being ticked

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
