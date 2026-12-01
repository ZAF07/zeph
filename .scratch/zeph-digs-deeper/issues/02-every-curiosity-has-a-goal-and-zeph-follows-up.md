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
  - Reload with `reload_prompt_unless_edited`.
- **Code rules.**
  - Learned: close it. The answer is kept by the usual memory steps.
  - Partly or not learned (not brushed off): keep it open and due again after the Agenda's wait (by directness), to be asked from a different angle.
  - Brushed off or "please don't ask": as today.
- **Reply Plan and Reply.** The Curiosity's goal and guess are shown. Zeph works toward the goal and keeps following up, naturally, building on what the User just said, until it's learned, the User brushes it off or goes short, or the moment changes. It never says the guess out loud. Reload with `reload_prompt_unless_edited`; add hand-merge steps to the deploy guide.
- **Model Call Log and Admin views** show goal, guess kind, outcome and guess result.
- **Eval cases** (drafted, not run): follows up after a vague answer; stops after a brush-off; never states the guess.

## Acceptance criteria

- [ ] The ADR is written and `CONTEXT.md` and the message-pipeline doc are updated
- [ ] New Curiosities carry a goal, and a guess with its kind when there is one (checked in the running app)
- [ ] A raised Curiosity gets an outcome and guess result at the end of the Conversation
- [ ] Learned closes; partly or not learned stays open and comes back after the wait; brushed off works as before
- [ ] In a `/run` chat, Zeph follows up after a vague answer and stops after a brush-off
- [ ] The Model Call Log shows the new fields
- [ ] Admin-edited prompts are kept; the deploy guide lists what to merge by hand
- [ ] Eval cases drafted; the owner is told which to run
- [ ] Tests cover planning the keeping answer (goal, guess kinds, outcome rules) and due-again timing
- [ ] Checks pass: `uv run pytest`, `uv run ruff check`, `uv run ruff format --check`, `uv run mypy src`; and if `web/` changes, `pnpm lint`, `pnpm format:check`, `pnpm typecheck`, `pnpm test`
- [ ] Each criterion above was checked in the running app (`/run`) before being ticked

## Comments
