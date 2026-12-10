# 19 — Being upset mid-Journey holds the Journey instead of dropping it

Status: completed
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

- [x] Struggling mid-Journey → reply is Casual, and the Direction keeps the Journey as held (rules test)
- [x] The next calm message → the held Journey is listed as current and can be due; the Director can pick it (Seam 1 test: Journey at Validate, a struggling message, then a calm one → Understand on the same Journey)
- [x] While held, the Casual Planner input names the open step and the answered questions (rules test on the input text)
- [x] Migration uses `reload_prompt_unless_edited`, with its own test; prod's stored prompts checked read-only and noted in Comments
- [x] Docs updated
- [x] Checked in the running app (`/run`, worktree stack, post to `/telegram/webhook`): a Journey at Validate, "so fucked yo", then a calm reply → Zeph listens, then goes back to the Journey without re-asking; evidence (`directions` rows, replies) in Comments
- [x] `uv run ruff check .`, `uv run ruff format --check .`, `uv run mypy` and `uv run pytest` pass

## Out of scope

- Stage Planner and Step Check prompts (issues 17, 18)

## Comments

### Implementation notes (10 Dec 2026, branch `worktree-cd-19-hold-journey`)

**Column choice: a new `directions.held_journey_id`, not `due_journey_id`.** `due_journey_id` already means "the Due Journey code marked for this reply" and feeds `next_due_count` at Conversation end. Reusing it on the upset Casual records would count those replies as "due and not taken" and push the Journey toward Overdue while Zeph was rightly listening. A separate nullable FK (set null on delete, like `due_journey_id`) keeps both meanings plain. Migration 0168 adds it.

**Rules** (`core/direction_rules.py`):
- `pick_held_journey_id(choice, current, listed, upset)`: code going Casual because they are struggling or the Safeguard was set off holds the Journey under way (the current record's Journey, or the Journey it already holds). A calm Casual (the Director's pick) keeps the hold while that Journey is listed; any Journey Direction ends it. A Casual the Director picks off a Journey, and `KEPT_DRIFTING_REASON`, hold nothing, as before.
- `ongoing_journey_id(current)`: the current record's Journey or its Held Journey. Used as `current_journey_id` for `list_marked` (so it is listed past the weekly cap) and by `hold_for_commitment` (so the commitment exception doesn't turn going back into Casual).
- `due_journey`: the Held Journey is due, while listed and active, **even after a natural stop**. This is what actually broke in prod: Share was reached at 17:35, so `reached_natural_stop` was true from then on and nothing could be due after 18:18. An agreed Follow-up time and a commitment follow-up still come first.
- `describe_held_journey_for_director`: the Director gets `HELD_NOTE` in place of the natural-stop note.
- Drift: going back is never a Drift, since the current Direction is Casual; the drift count carries on from the Journey's last record (`drift_count_on`), as before. Not changed: `turns_held` still restarts at 1 when going back (the issue only noted it).

**Casual Planner** (`core/held_journeys.py`): `describe_held_journey` writes a short section: Journey name, stage and open step, "do no work on it", and the last 3 Stage Plan aims on that Journey in this Conversation, each with the User's texts that followed Zeph's reply (aims cut to 160 characters, answers to 200). The `/run` found that Zeph's replies are often two texts, and the first version stopped at the second one and paired nothing. Fixed, with a rules test for it.

**Prompts:** `conversation_director_prompt` gets a "Held Journey" bullet in the Due Journey section and a mention in its "you are given" line. `casual_planner_prompt` gets the held Journey in "What you are given" and one line: "When a Journey is held open, do no Journey work while they are upset, and never ask again what they already answered on it." Migration 0168 reloads both with `reload_prompt_unless_edited`.

**Prod's stored prompts (checked read-only, `ssh zeph-deploy`, 10 Dec 2026):** sha256 of the stored `conversation_director_prompt` = `b55001dd…5e3a` and `casual_planner_prompt` = `8c366a22…1297`, both equal to the seed on `main` (`scripts.seed_prompt_hash`). Neither was edited by an Admin, so 0168 will reload both in prod.

**Check, don't build: is "struggling" too broad?** Yes, it looks too broad. The 18:18 Understanding (prod `model_calls`, read-only) for "…Which I don't think we did / …no evidence / What should I do then" answered `mood: "uncertain"`, `intensity: "medium"`, feelings read as "disappointment… some self-doubt", wants "a concrete next step", and still `struggling: true`. The prompt's rule is one line: "true if they are struggling right now: upset, scared, grieving, hurting or overwhelmed". Mild disappointment plus asking for advice fits "upset" for the model. Suggested follow-up issue: tighten `struggling` in `understanding_prompt` (e.g. only for clear distress: high intensity, saying they can't cope, crying, panic; asking what to do and mild disappointment are not struggling), with Eval cases from this chat (18:01 "So fucked yo" → true; 18:18 → false). Not filed: the owner decides.

### Evidence

**Tests:** `tests/test_held_journey_rules.py` (14 rules tests: hold on upset, hold carried while upset, calm Casual keeps it only while listed, Journey Direction ends it, the Director's own Casual off a Journey and kept-drifting hold nothing, `ongoing_journey_id`, due even after a natural stop, commitment exception, no Drift on going back, Director note, answers paired across two-text replies, long text cut, Casual Planner note text). `tests/test_held_journey.py` (Seam 1: a Journey at Validate, two answers, "So fucked yo" → Casual, no Director call, `held_journey_id` set, Casual Planner input names "step Validate" and `- <ask> They said: "<answer>"`; a second upset message carries the hold; a calm message → Director sees "Held Journey: [1]" and "Due Journey", picks Understand on the same Journey, held cleared, not drifted, drift 0. Second test: a calm Casual keeps the hold and the due mark). `tests/test_held_journey_migration.py` (each prompt reloaded where unedited, kept where edited; the column comes and goes).

**`/run` (10 Dec 2026, worktree stack 8020/5452, real models, only the chat channel swapped to `load_test`, migrated to 0168):** an Admin User (Understand Tier, Telegram link) seeded with a Formulation "Friends who go quiet" (Mind-reading, Exploring, shared 2 days ago, 3 supporting Observations) and its Understand Journey at Validate. Messages posted to `/telegram/webhook`, one Conversation:

| time | User | Direction record | Zeph |
|---|---|---|---|
| 11:00 | "hey. been thinking about the friends thing again, the housewarming crew went quiet again" | understand, Journey 3cad2185, due 3cad2185, held 1 | "…what were you doing? Sitting there refreshing, or just noticing it and moving on?" |
| 11:01 | "yeah. like I always start the plans and then after, nothing. nobody checks in" | understand, held 2 | "…did you send anyone anything yourself, or were you kind of waiting…?" |
| 11:02 | "I waited. I wanted us to walk away feeling closer, like I matter to them. but nobody texted" | understand, held 3 | "…What did you end up telling yourself that night?" |
| 11:03 | "So fucked yo. I feel like shit, like nobody actually gives a fuck about me. I can't deal with this tonight" | **casual, Journey empty, held_journey_id 3cad2185**, "They are struggling: Casual, to listen.", Director not asked | "Yeah. That's a lot to be carrying right now…" / "…This doesn't need solving tonight." |
| 11:12 | "I just feel so alone with it all, it hurts" | **casual, held 3cad2185** (carried), struggling | "I know. It really does hurt…" / "You're not sitting with it unheard, okay. I'm here…" |
| 11:13 | "ok. thanks. I'm a bit calmer now, sorry about that" | **casual, due 3cad2185, held 3cad2185**, Director asked: "Still coming down from the raw moment and apologizing; stay Casual to reassure rather than reopen the Journey now" | "Nothing to be sorry for…" / "…No agenda tonight." |
| 11:14 | "haha yeah. ok I'm good now honestly. where were we" | **understand, Journey 3cad2185, due 3cad2185, held empty, drift 0, not drifted**: "They're calm again and asking where we were; the held Journey is due and can resume at Validate without pressure." | "We were on the housewarming, and on what your head did with the silence that night. It got from 'nobody texted' to 'nobody actually gives a fuck about me' pretty fast…" / "…since that night, have you messaged any of them? Or held off?" |

- The Director's input at 11:13 and 11:14 (before the review wording fix below) listed "[1] Friends who go quiet: Understand, step Validate, active, Due Journey…" and "Held Journey: [1] Friends who go quiet was under way when they got upset, so Zeph went Casual to listen. It is still open and marked due…".
- The Casual Planner's input at 11:12 (after the fix) had "A Journey is held open: Friends who go quiet (Understand, step Validate). Zeph paused it because they got upset. Do no work on it in this reply…" followed by the three asks, each with "They said: …" (their 11:01, 11:02 and 11:03 texts). At 11:03, before the fix, it said "None in this Conversation."; that is the bug the `/run` found (two-text replies), fixed and rebuilt before 11:12.
- Going back did not re-ask what was answered: the 11:14 reply built on "I waited" and the "nobody gives a fuck" story, and asked something new.

### Code review (10 Dec 2026)

Standards: no hard violations. Fixed: the rule renamed `pick_held_journey_id` (it clashed with the field name), and the one-method `HeldJourneyNotes` class became the plain function `describe_held_journey(repositories, …)`, like `list_life_areas`. Left as is: `held_journey: str` follows the planner's other text sections; the "find by id" `next(...)` shape is used in three different types, so a shared helper wouldn't simplify things.

Spec, fixed:
- A Held Journey whose step waits for an agreed time still to come was marked due. It now gets the same `waits_for_agreed_time` check as any other candidate. Rules test added.
- `HELD_NOTE` said "marked due" even when a Follow-up or commitment follow-up went first. It now says go back "when it is the Due Journey", and the natural-stop note still shows whenever no Journey is due. The seed prompt line was changed to match.
- The Casual Planner note no longer says they are upset after a calm message where the Director kept Casual: "Zeph paused it when they got upset; the Director decides when to go back to it."

Spec, kept on purpose:
- A Direct ask is not held: it has no step to come back to, and the Director spots a new ask anyway. Rules test added.
- The held Journey is due even after a natural stop. Item 4 says natural stops "behave as before", but item 2 says the held Journey "can be due". In prod the natural stop (Share reached at 17:35) is what stopped Journey 4 being due after 18:18, so item 2 can't be met without this. Item 4 still holds for every Journey that isn't held.
- Safeguard: the hold is kept all Conversation, since the Safeguard stays set off. The Casual Planner note only tells it not to do Journey work, so it does no harm.
- Issue files 17, 18 and 20 and the README in the first commit: the owner committed the same files to `main` meanwhile (`44854548`). The rebase kept `main`'s versions; only issue 19 carries my notes.

**Re-check after the review fixes (`/run`, same stack, rebuilt, 11:30):** "honestly it's hitting me again, I feel like crap about all of it" → casual, struggling, `held_journey_id` 3cad2185; the Casual Planner note read "…Zeph paused it when they got upset; the Director decides when to go back to it. Do no work on it in this reply…". Then "ok I'm alright now, sorry. carry on" → casual, due 3cad2185, held 3cad2185, Director: "Still coming down from a raw wave and apologising; stay Casual to reassure…"; its input had the new note "Held Journey: [1] Friends who go quiet … It is still open. Go back to it at a calm message, where it left off, when it is the Due Journey…". Going back was shown at 11:14 above.

**Checks (after rebase on `44854548`):** `uv run ruff check .` all passed; `uv run ruff format --check .` 1384 files already formatted; `uv run mypy` no issues in 388 source files; `uv run pytest` **3331 passed** in 7 min 59 s.

## Completion

- Completed: 2026-12-10
- Commit: 25346738 (merge "Merge conversation-director issue 19: being upset mid-Journey holds the Journey"; work in 008df0e7, 24e4ab35, f5148492)
