# 07 — One Agenda place is always kept for a part of life

Status: completed
Track: B (Agenda)
Blocked by: 05

## Parent

`.scratch/zeph-digs-deeper/PRD.md` (user stories 54–57). Follows issue 05 (`archive/05-zeph-digs-when-the-agenda-is-thin.md`, ADR-0035).

## Why

Issue 05 gave part-of-life aims only to Agenda places Patterns leave free. With the starting Agenda size of 3, a User with three noticed or suspected Patterns (the owner on prod) never gets one, so Zeph stops turning everyday chat toward them and only asks about what its Patterns already cover. The owner decided (1 Dec 2026) that one place is always kept for a part of life, so Zeph keeps getting to know the User while it discovers Patterns.

## What to build

- **One kept place.** Besides the Admin-set Agenda size, one more place always goes to a part-of-life aim: the part of life with the fewest Observations for this User (ties by area order), as issue 05 picks it. Patterns keep their places as before. Unmatched Patterns and the other parts of life still take only places Patterns leave free within the Agenda size.
- If every part of life is resting or stopped, the kept place stays empty.
- Pacing, brush-off, rest, wake, stop and directness rules are unchanged; Zeph still asks at most the Admin-set number of Curiosities per Conversation.
- **Docs:** amend ADR-0035; update `CONTEXT.md` (Agenda), `docs/pattern-pipeline/README.md` and the Admin hint for "Explorations on the Agenda".

## Acceptance criteria

- [x] With the Agenda size filled by Patterns, a part-of-life aim still gets a place and an aimed Curiosity
- [x] The kept place goes to the part of life with the fewest Observations; free places within the Agenda size go to unmatched Patterns, then the other parts of life
- [x] Patterns keep every place they had before
- [x] ADR-0035, `CONTEXT.md`, the pattern-pipeline doc and the Admin hint are updated
- [x] Tests cover the kept place in Agenda planning
- [x] In a `/run` check, a User whose Agenda size is filled by Patterns gets a part-of-life aim at Conversation end
- [x] Checks pass: `uv run pytest`, `uv run ruff check`, `uv run ruff format --check`, `uv run mypy src`
- [x] Each criterion above was checked in the running app (`/run`) before being ticked

## Comments

### 1 Dec 2026: built and checked

**Decisions made while building (owner, please confirm):**
- The kept place is on top of the Agenda size, not taken out of it, so Patterns keep every place they had (the owner's 3 noticed Patterns keep 3 places, and a part-of-life aim gets a 4th). An Agenda size of 0 still gives the kept place; Pattern exploring (the Feature) is how to turn the Agenda off.
- The kept place goes to the highest-ranked part of life, which is the one with the fewest Observations (ties by area order), as issue 05 ranks them. Free places within the size then go to unmatched Patterns, then the other parts of life.

**Evidence from the running app** (worktree stack, real models, logging chat channel, Conversation ended by moving its times back), checked before and again after rebasing on issue 02 (database at 0118):
- Agenda size set to 1. One story ("my sister asked me to help her move … i said yes straight away because i didnt want her upset with me") was tagged at Conversation end. CONF.AVOID.BELONG became noticed and took the one place, with its "another part of their life" question. A part-of-life aim (approval, an area with no stories yet) still got its kept place and an aimed Curiosity (aim `opening`). Before the rebase the same run also made a second noticed Pattern, which waited, so Patterns filled the size and the kept place was still given.
- Docs: ADR-0035 has an amendment section; `CONTEXT.md` (Agenda, Exploration), the pattern-pipeline doc and the Admin hint for "Explorations on the Agenda" say a place is kept.
- Tests: `test_with_every_place_taken_by_patterns_a_part_of_life_keeps_its_own_place`, `test_with_no_part_of_life_to_ask_the_kept_place_stays_empty`, and three issue-05 placement tests updated for the kept place; the end-to-end Admin-view test now runs with Agenda size 0.
- Checks after rebasing on main (59e52d13): `uv run pytest` 2825 passed; `ruff check`, `ruff format --check` and `mypy src` clean. No web files changed.

**Caveat:** Zeph still asks at most one Curiosity per Conversation, and the kept aim is listed after Pattern questions, so while Pattern questions are waiting it may be picked rarely. It is offered every time; the Reply Plan picks what fits the moment. Worth watching on prod.

No Eval cases are new; the drafted issue-05 case `free-place-practical-chat-turned-toward-them` covers this behaviour.

## Completion

- Completed: 2026-12-01
- Commit: aebfe6d4 "Zeph digs deeper issue 07: one Agenda place is always kept for a part of life"
