# 19 — Being upset mid-Journey holds the Journey instead of dropping it

Status: ready-for-agent
Track: B
Blocked by: —

PRD: "Conversation Director". ADR-0044. Read `docs/message-pipeline/README.md` first. Same prod chat as issue 17 (owner, 10 Dec 2026 SGT); read `directions` and `model_calls` read-only with `ssh zeph-deploy`.

## Why

Journey 4 was at Validate, Direction Understand, `turns_held` 15. Then:

- 18:01 "…So fucked yo" → Understanding set `struggling`. `skip_reason` in `core/direction_rules.py` picked Casual without asking the Director ("They are struggling: Casual, to listen."). That Direction has `journey_id` empty.
- 18:08 the Director went back to Journey 4 (good), but `turns_held` restarted at 1.
- 18:18 "What should I do then" → `struggling` again → Casual with no Journey.
- 18:19 onward the Director was asked but picked Casual every time: "no Journey is marked due, so Zeph stays Casual and does not reopen Journey 4". The last Direction had no Journey, so `due_journeys.list_marked` got `current_journey_id=None` and Journey 4 was no longer current or due.
- The Casual Planner didn't know a Journey step was open or what had been answered. At 18:22 it asked "what would you want it to get you?", already answered at 18:08. The User: "I feel like we're going in circles here".

Listening when someone is upset is right. Losing the Journey for the rest of the Conversation is not.

## What to build

1. **Hold the Journey.** When code picks Casual because they are struggling (or the Safeguard was set off) while the current Direction is on a Journey, the new Direction still records that Journey as held: e.g. keep it as `due_journey_id`, or add a `held_journey_id`. Pick the simplest fit with the existing `directions` columns and say why in Comments. The reply stays Casual: no Journey work while they are upset.
2. **Come back to it.** On the next message that isn't struggling, the held Journey counts as current for `list_marked` and the Director (so it is listed and can be due), and the Director prompt is told it was paused because they were upset. The Director still decides whether it's a good moment.
3. **Casual Planner knows.** While a Journey is held, the Casual Planner's input says which Journey and step are open, and what the User already answered in this Conversation, so it doesn't ask again. Short, a few lines. One line in `casual_planner_prompt`: don't re-ask what's answered; don't do Journey work while they're upset.
4. `drift_count` and natural stops behave as before; a held Journey is not a drift.
5. Prompt changes reloaded by migration with `reload_prompt_unless_edited`; check prod's stored copies read-only first.
6. Update `docs/message-pipeline/README.md` and the "Conversation Director" section of `CONTEXT.md` with the held Journey.

Check, don't build: at 18:18 "What should I do then" was read as struggling. Note in Comments whether the Understanding's struggling rule looks too broad; if so, suggest a follow-up issue.

## Acceptance criteria

- [ ] Struggling mid-Journey → reply is Casual, and the Direction keeps the Journey as held (rules test)
- [ ] The next calm message → the held Journey is listed as current and can be due; the Director can pick it (Seam 1 test: Journey at Validate, a struggling message, then a calm one → Understand on the same Journey)
- [ ] While held, the Casual Planner input names the open step and the answered questions (rules test on the input text)
- [ ] Migration uses `reload_prompt_unless_edited`, with its own test; prod's stored prompts checked read-only and noted in Comments
- [ ] Docs updated
- [ ] Checked in the running app (`/run`, worktree stack, post to `/telegram/webhook`): a Journey at Validate, "so fucked yo", then a calm reply → Zeph listens, then goes back to the Journey without re-asking; evidence (`directions` rows, replies) in Comments
- [ ] `uv run ruff check .`, `uv run ruff format --check .`, `uv run mypy` and `uv run pytest` pass

## Out of scope

- Stage Planner and Step Check prompts (issues 17, 18)

## Comments
