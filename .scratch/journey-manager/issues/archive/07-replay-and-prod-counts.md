# 07 — Replay and prod counts

Status: completed
Type: task
Track: either
Blocked by: 01, 02, 03, 04, 05, 06, 09, 11
Grill: decided-by-Claude notes (success measured by prod counts and real turns)
PRD stories: 32, 59

## Parent

`.scratch/journey-manager/PRD.md`

## What to build

- **Prod count script** like `scripts/measure_moment_to_journey.py` (read-only over `ssh zeph-deploy`, per User per week in their time zone, named): Understand replies that only asked; replies built on knowledge; explaining replies retried / web / fallback (04's log); a question asked twice; Journeys ending Aware / Revised / Rejected / Inconclusive / Paused; turns spent in Explore it together; knowledge offered that landed. A count whose data doesn't exist before release says "n/a".
- **Baseline:** run it with `--since` over the two weeks before release; old-shape counts (only asked, with knowledge) work on past Stage Plans.
- **Replay:** the owner's 11–12 Dec friends chat with the new code, using the replay kit in `.scratch/knowledge-led-replies/replay/`, side by side with what prod said. It runs after the calibration batch (09) and 11, not the full backfill (10); the items the chat uses are in the calibration batch. Remind the owner it costs model calls before running.

## Acceptance criteria

- [x] Script tested as `tests/test_moment_to_journey_measures.py` is
- [x] Baseline pasted under Comments
- [x] Replay written to `.scratch/journey-manager/replay/REPLAY.md` for the owner

## Comments

### Baseline (13 Dec 2026, ~16:45 SGT, Asia/Singapore)

`uv run python -m scripts.measure_journey_manager --since 2026-11-29`, read-only over `ssh zeph-deploy`. Prod is at migration 0188, so none of this release is live: these are the two weeks before release. Weeks start Monday in each User's time zone (all three Users are on UTC+8: Asia/Singapore or Asia/Kuala_Lumpur). Stage Plans only exist from the week of 7 Dec, so the week of 30 Nov has no rows.

**Understand replies that only asked / built on knowledge** (plans that got a reply):

| User | Time zone | Week from | Only asked | Built on knowledge | Understand replies |
|---|---|---|---|---|---|
| Drey | Asia/Kuala_Lumpur | 2026-12-07 | 1 | 0 | 7 |
| Fauziah | Asia/Singapore | 2026-12-07 | 14 | 0 | 21 |
| zaf | Asia/Singapore | 2026-12-07 | 35 | 2 | 53 |

**Knowledge rule (ok / retried / web / fallback):** n/a for every User (plans before release don't have it). Understand replies: Drey 7, Fauziah 21, zaf 53 (re-run after the review fixes, which count replies, not every plan).

**Journey questions asked twice:** n/a (prod has no `journey_questions` table yet).

**Understand Journey ends:**

| User | Time zone | Week from | Aware | Revised | Rejected | Inconclusive | Paused |
|---|---|---|---|---|---|---|---|
| zaf | Asia/Singapore | 2026-12-07 | 0 | 1 | 0 | n/a | 0 |

**Understand turns per state** (old names: Validate became Explore it together):

| User | Time zone | Week from | State | Turns | Journeys |
|---|---|---|---|---|---|
| Drey | Asia/Kuala_Lumpur | 2026-12-07 | explore | 7 | 1 |
| Fauziah | Asia/Singapore | 2026-12-07 | share | 2 | 1 |
| Fauziah | Asia/Singapore | 2026-12-07 | validate | 19 | 1 |
| zaf | Asia/Singapore | 2026-12-07 | share | 3 | 1 |
| zaf | Asia/Singapore | 2026-12-07 | validate | 50 | 1 |

**Knowledge offered that landed:** n/a (prod has no `journey_knowledge_offered` table yet).

Read: before release, 50 of 81 Understand replies only asked and 2 were built on knowledge; Validate (now Explore it together) held 69 of 74 turns past Get context, on 2 Journeys.

### Replay, first run, stopped early: the Observe loophole (13 Dec 2026, 16:45–17:08 SGT)

Owner approved the spend (both chats, prod's models: Sonnet for the Journey check, the Understand planner and the reply; about $5). Kit in `.scratch/journey-manager/replay/` (seeded look-alike User "Sam", Asia/Singapore, Journey at Explore it together with empty Journey memory, as the release migrations leave a live Journey; Zeph's 17:31 question in an open Conversation).

Stopped after turn 12 of 23 ($2.48 spent, about $0.21 per reply). Of the 11 replies with a plan: 3 built on an item (Explain 16:50, Reframe 16:54, Reframe 17:03), 1 on a web source (Explain 17:05), 2 Get curious, 1 Synthesise, and **4 Observe with no item**, two of which read into their words with no knowledge behind them:

- 16:58 "That sounds more like a rule you landed on than something you actually feel."
- 16:59 "It looks like you stopped waiting on them, which might be how you keep these friendships going…"

That is explaining from the model's own reasoning (ADR-0051). Another session raised it; the owner confirmed it here: **do it in issue 07** (grill Q15). Built (commit 2ab963ed): the plan's `interprets` flag; `explains_without_knowledge` counts an interpreting plan as explaining in any Move; the fallback turns it off; Observe's how-to and the planner prompt say so (migration 0197, reloaded unless edited; hand-merge steps in `docs/PROMPT_EDITS_AND_DEPLOYS_GUIDE.md`). Test: `test_an_explaining_plan_with_no_item_is_asked_again_and_the_second_is_used[Observe that interprets]`, red without the change and green with it. The replay is run again from the start on a fresh User (`journey-manager-2`).

Also seen in run 1, turn 1: Zeph asked the 17:31 question again ("Short version is plenty…"). The seeded Journey memory didn't hold it, as it won't for a Journey live at release: questions asked before release aren't in memory.

### Replay, second run, stopped early: the Observe fix held; Journey talk leaked to Casual (13 Dec 2026, 17:14–17:27 SGT)

Fresh User `journey-manager-2`, same kit, after the Observe fix. The owner stopped it after about 9 turns ($1.43) to save spend, since a final shorter run follows. What it showed:

- **The Observe fix held:** Observe plans had `interprets` false and only linked; the reading came as Reframes built on items (17:18 "Three kinds of friendship", 17:22 "Dichotomy of control"), which fit the moment, stayed true to the items and didn't name them. Every Understand plan met the rule `ok`.
- **A new leak, through the Director:** at 17:20:15 "What do you mean? / And yes of course / He's ALWAYS been like that / The few times he actually reaches out was during Covid", a reply to Zeph's Journey reply, went Casual ("mid-topic and waiting on Zeph, not an Opening… the Due Journey waits"). The Casual plan (Offer a perspective) did use an item ("Three kinds of friendship", correcting the other session's "no item"), but the reply added a reading the item doesn't give: "the part that seems to sting isn't really the shallow chat. It's the 'ALWAYS'… That's just my read." Casual has no knowledge rule.

Another session raised it; the owner confirmed here: **fix the Director in issue 07** (grill Q16), then a final half-length replay once issue 10 merged. Built: the Director names `leave_reason` when it goes Casual while on a Journey; `hold_on_journey_talk` keeps the Journey when it names none (not after a natural stop, on a Direct ask, or when the Journey isn't listed); prompt lines (Openings are only for starting a Journey); migration 0198 reloads the Director prompt (prod's is the seed). Test: `tests/test_journey_manager.py::test_casual_turns_leave_the_journey_alone_and_going_on_plans_from_its_state` now sends "What do you mean?" with a Casual pick and no reason (kept on the Journey, planner called) and "can we stop this for now" with `asked_to_stop` (Casual). Red with the rule switched off, green with it. Six existing tests that went Casual mid-Journey now name their reason (`said_no`, `strong_new_moment`, `not_now`).

### Replay, runs 3 and 4 (final), turns 4–15 (13 Dec 2026, 17:40–18:26 SGT)

After the rebase onto issue 10 (all 89 published versions hold 3 examples and look-alike questions: checked 89/89/89 in the worktree database at 0198). Both start at turn 4 with turns 1–3 seeded as prod had them (`history.py`).

- **Run 3** ($2.26, before Q17): the 7-text banter burst counted 3 Drifts across its restarts, passed the limit, and turns 7–15 went Casual (Q17, issue 12).
- **Run 4, final** ($2.41, Q15–Q17 built, the Director prompt loaded from the seed with `prompts_from_seed.py`): 11 of 12 replies on the Journey; 6 built on knowledge (5 items, 1 web source); every reading had knowledge behind it, the other 6 asked, linked or gave their words back; no item named; the banter burst counted no Drift. Turn 4 went Casual because the seeded history has no Direction (no current Journey), not because of Q16.
- **Found, not fixed:** the Journey check's self-corrected answer (two JSON objects) can't be read and is dropped, and curly vs straight apostrophes can refuse a correct quote. Suggested as its own issue.

Total replay spend: $8.58 (owner approved each run). Written up for the owner in `.scratch/journey-manager/replay/REPLAY.md`.

## Completion

- Completed: 2026-12-13
- Evidence, per criterion:
  - **Script tested like the moment-to-journey one:** `scripts/measure_journey_manager.py` with six selects in `scripts/journey_manager_measures/`; `tests/test_journey_manager_measures.py` (one select per measure; each is one read-only select that runs on the test database; a missing table prints "n/a" and any other error fails the run): 8 passed. Running app: run read-only on prod (`--since 2026-11-29`, exit 0, new counts "n/a" at migration 0188) and on the worktree database after the replays (post-release rows: per User, 6 of 11 replies built on knowledge in the final run, knowledge rule ok/retried/web counted, 0 questions asked twice of 6, 13 knowledge offers with how they landed). Review fixes: questions asked twice counted from replies (an exact repeat reuses the same row), knowledge rule counts replies and says 0 after release, "n/a" only for a missing table, counts per User not per name.
  - **Baseline under Comments:** "Baseline (13 Dec 2026, ~16:45 SGT)": before release 50 of 81 Understand replies only asked, 2 built on knowledge, Validate held 69 of 74 turns past Get context.
  - **Replay for the owner:** `.scratch/journey-manager/replay/REPLAY.md`, four runs ($8.58, each approved by the owner), the final one per reply, with the full side-by-side turns of each run beside it.
- Built here as well, on the owner's decisions during the replay (grill Q15–Q17, ADR-0051, PRD):
  - Q15, an Observe that interprets needs an item: `interprets` on the Stage Plan, the knowledge rule treats such a plan as explaining (`tests/test_understand_knowledge_rule.py`, red without the change); migration 0197 reloads the planner prompt and Observe's how-to unless edited (prod's planner prompt is Admin-edited: hand-merge steps in `docs/PROMPT_EDITS_AND_DEPLOYS_GUIDE.md`).
  - Q16, a reply to Journey talk stays on the Journey: the Director's `leave_reason` (`LeaveReason`), `hold_on_journey_talk` (`tests/test_journey_manager.py`, red without it; `tests/test_direction_rules.py` for each branch); migration 0198 reloads the Director prompt (prod's is the seed).
  - Q17, talk on the Journey's own topic is no Drift: Director prompt lines; a Drift is taken back when the Journey check keeps an answer or words (`tests/test_drift.py`, red without it).
  - Running app: replay run 4 (all three on, 11 of 12 replies on the Journey, every reading built on knowledge, the banter burst no Drift).
- Filed: issue 12 (one Message, one run: bursts, the Safeguard and the Understanding run once per Message). Suggested, not filed: the Journey check dropping a self-corrected answer, and curly vs straight apostrophes refusing a correct quote (REPLAY.md).
- Checks: ruff, ruff format and mypy pass; full backend suite 3803 passed (15m09s) after the rebase onto main (78ef6ca8).
- Commit: da20e2dd (merge into main: "Merge journey-manager issue 07: replay and prod counts"); branch commits 6189b7d5, 9fbb447c, dbb629f0, 8d855750, cedf7061, 51392aee, 3c54a543, 789478af, f9a6a1c3, 80c2023b, 66e7f830
