# 07 — Replay and prod counts

Status: ready-for-agent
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

- [ ] Script tested as `tests/test_moment_to_journey_measures.py` is
- [ ] Baseline pasted under Comments
- [ ] Replay written to `.scratch/journey-manager/replay/REPLAY.md` for the owner
