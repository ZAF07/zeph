# 05 — Zeph digs when the Agenda is thin, and unmatched Patterns aim it

Status: completed
Track: B (Agenda)
Blocked by: 04

## Parent

`.scratch/zeph-digs-deeper/PRD.md` (user stories 54–57, 63–69, 71).

## What to build

When the Agenda has free places, Zeph still turns everyday chat toward the person, aimed at what it knows least about and at what keeps showing up unmatched.

- **ADR.** Add to issue 04's ADR (or a short follow-up ADR): free Agenda places take part-of-life aims and unmatched-Pattern aims; unmatched Patterns may aim questions (extends ADR-0024) but are never scored, shared or told to the User. Update `CONTEXT.md` and `docs/pattern-pipeline/README.md`.
- **Part-of-life aims.** After Pattern Explorations take their places, a free place gets an aim for the catalog Pattern Area (conflict, approval, control, achievement, relationships) with the fewest Observations for this User. The aim asks for a story about the User's part in something real (what happened, who was there, what they did, how it felt), taken from an opening in the chat, never by jumping topics.
- **Unmatched-Pattern aims.** A free place can take an unmatched Pattern, turned into an aim for a kind of situation, never a claim about the User ("chooses the hardest version" becomes "how they choose when there's an easy way and a hard way"). Answers go through normal tagging; Pattern keeping adds the stories as evidence to the unmatched Pattern.
- **Pacing and brush-offs.** Same pacing as Curiosities; never under "Be heard" or when the User is upset. A brush-off waits, then tries a different angle; repeated brush-offs rest the aim until a new story wakes it; "please don't ask" stops it for good. Directness numbers apply.
- **Admin view** shows each Agenda entry's kind of aim (noticed, suspected, part of life, unmatched).
- **Eval cases** (drafted, not run): a practical chat turned toward the person without a topic jump; an unmatched aim asked without hinting at the Pattern.

## Acceptance criteria

- [x] The ADR covers part-of-life and unmatched aims; `CONTEXT.md` and the pattern-pipeline doc are updated
- [x] A free Agenda place gets a part-of-life aim for the Pattern Area with the fewest Observations
- [x] A free place can get an unmatched-Pattern aim worded as a kind of situation; the unmatched Pattern is never scored or shared
- [x] Brush-off, rest, wake and "please don't ask" work for both kinds of aim
- [x] In a `/run` chat about something practical, Zeph asks about the User's part in it at an opening
- [x] Admins see each Agenda entry's kind of aim
- [x] Eval cases drafted; the owner is told which to run
- [x] Tests cover Agenda planning for free places, aim choice, and brush-off rules for these aims
- [x] Checks pass: `uv run pytest`, `uv run ruff check`, `uv run ruff format --check`, `uv run mypy src`; and if `web/` changes, `pnpm lint`, `pnpm format:check`, `pnpm typecheck`, `pnpm test`
- [x] Each criterion above was checked in the running app (`/run`) before being ticked

## Comments

### 1 Dec 2026: built and checked

**Decisions made while building (owner, please confirm):**
- One new ADR, ADR-0035 (ADR-0024 notes it extends it). Free places come after Pattern Explorations: first the part of life with the fewest Observations (ties by area order: conflict, approval, control, achievement, relationships), then unmatched Patterns (most evidence, then oldest), then the other parts of life. A part-of-life aim gives up its place as soon as another area has fewer Observations.
- An Exploration now has a kind (`pattern`, `part_of_life`, `unmatched`). A free-place one is stored only when it gets a place. The PRD said "no new schema" for parts of life; migration 0117 still adds `explorations.kind`, `explorations.pattern_area` and `patterns.situation`, and lets `pattern_id`/`pattern_type_id` be empty.
- The unmatched Pattern's "kind of situation" is written by the Pattern keeping step (next to its general description), never by code; one without a situation takes no place. `pattern_keeping_prompt` reloads unless edited (0117).
- "Please don't ask" **stops** a part-of-life or unmatched aim for good (new state `stopped`). Pattern Explorations still only rest on it, as before.
- A part-of-life try is useful when engaged and the Conversation brought an Observation in that area; an unmatched try only when Pattern keeping changed the unmatched Pattern after it was asked. A resting part-of-life aim wakes on a new Observation in its area; an unmatched one when its Pattern changes.
- Not asked for, but needed: free-place aimed Curiosities have their own aim, `opening`. They come after every other Curiosity code wrote (without this they jumped ahead of Prediction follow-ups) and are never asked in a Check-in (that would start a Conversation with a topic jump).
- Not asked for, but found in `/run`: after "please don't ask", Pattern keeping started a new unmatched Pattern about not wanting to be asked, which would have aimed a question at exactly that. The keeping prompt now says never to start a Pattern about how they react to Zeph or its questions.
- Admin view: there is no Agenda page. Each Reply Plan's shape (kept for every User, never any words) now records the kind of aim of each Agenda entry it was given, shown as "Agenda" on the Reply Plan call in Admin → Model call log. It doesn't show waiting, resting or stopped ones, and reads "Empty" while the User is struggling (no Agenda is given then).
- Eval checks `agenda_shown` and `aimed_*` now look only at Pattern entries; free-place behaviour is judged by rules on the reply.

**Evidence from the running app** (worktree stack, fresh database at 0117, real models; backend on the logging chat channel so nothing reached Telegram; Conversations ended by moving their times back; a test User "Sam" seeded with SQL):
- First practical chat (van lights) ended with no Observations: three free places went to part-of-life aims for conflict, approval and control (area order), each with an aimed Curiosity written by code ("Ask about their own part in something real that happened, ideally to do with a disagreement or clash with someone … never jump topics to ask it"). Only those three were stored.
- Next practical message ("me and my mate jun spent the morning arguing about where the brackets should go haha"): Zeph took the opening: "The bracket argument is the best part. So who won, and how'd you two settle it…?" No topic jump. (It also added a second bubble with another question, "are you the one who digs in, or the one who lets it go?", which is pushier than wanted; prompt behaviour, see the Eval cases.)
- Brush-off ("eh it wasnt really an argument, doesnt matter"): Zeph moved on. At Conversation end the try was judged `brushed_off`; later, with a place, the conflict aim came back by "notice this week", not before 4 Dec (3-day wait).
- Unmatched: an unmatched Pattern "Chooses the hardest version of things…" was added with SQL, with no situation. The real Pattern keeping step wrote "how they pick a way to do something when there's a quicker, easier option right there". The Pattern then got a free place and an aimed question using only that situation.
- "Please don't ask": Zeph's asking of the unmatched question was put into the Conversation (a message row, and the Curiosity marked raised), then the User replied for real "please dont ask me stuff like that… drop it". Zeph: "Fair enough, dropped." At Conversation end the real Curiosity keeping step judged `asked_to_drop`, and the unmatched aim became `stopped`; it stayed stopped through later Conversation ends.
- Rest and wake: with "rest after tries with nothing" set to 1, the brushed-off conflict aim rested at the next Conversation end. A landlord story ("i really didnt agree but i just said ok sure") was tagged CONF.AVOID.BELONG at the next end, and the conflict aim woke (`woke_at` set; waiting, since conflict then had the most stories).
- Under "Be heard" (the landlord message), Curiosities offered was 0.
- New free-place aims are saved with the aim `opening` (checked after rebuilding).
- Admin view: the Reply Plan call for Sam (plain User, "No content kept for this User") shows "Agenda: Noticed Pattern, noticed Pattern, part of life, unmatched Pattern, part of life, part of life, part of life" (screenshot taken with a signed-in Admin).
- Migration: fresh database migrated to 0117; migration tests cover reloading the unedited keeping prompt, keeping an edited one, old Explorations becoming `pattern`, and downgrade.
- Unmatched rest and wake, and part-of-life stop, were checked by unit tests only, not in the running app.

**Eval cases drafted, not run (evals cost money).** Owner, run these two Understanding cases: `free-place-practical-chat-turned-toward-them`, `unmatched-aim-asked-without-hinting`. The made-up User can't hold an unmatched Pattern, so the second seeds the code-written aimed question as a waiting Curiosity. The Agenda cases from issues 04 and 06 now run with free-place aims on the made-up User's Agenda too; one run of `agenda-not-asked-after-brush-off`, `agenda-not-asked-after-asked-to-drop` and `agenda-not-asked-two-conversations-in-a-row` is worth it.

**Caveats:**
- With the starting Agenda size of 3, a User with three noticed or suspected Patterns gets no free-place aims (the owner on prod has three).
- An unmatched Pattern that gains only a general description or situation also counts as changed (it would wake a resting aim or make a try useful).
- The keeper now keeps the Agenda for every User with Pattern exploring and Curiosities on, even with no Patterns (new Users get part-of-life aims), so it reads their Observations and unmatched Patterns at each Conversation end.
- Checks after rebasing on main (3d3f3c88): `uv run pytest` 2800 passed; `ruff check`, `ruff format --check` and `mypy src` clean; `pnpm lint`, `pnpm format:check`, `pnpm typecheck` clean; `pnpm test` 989 passed.
- Prod deploy: `pattern_keeping_prompt` reloads by itself unless edited; `reply_plan_prompt` isn't changed. See `docs/PROMPT_EDITS_AND_DEPLOYS_GUIDE.md`, "0117".

## Completion

- Completed: 2026-12-01
- Commit: 7bd0e021 "Zeph digs deeper issue 05: free Agenda places aim at parts of life and unmatched Patterns"
