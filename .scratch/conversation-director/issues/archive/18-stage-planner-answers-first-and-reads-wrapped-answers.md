# 18 — Understand Stage Planner answers first and stops chasing examples; planners read wrapped answers

Status: completed
Track: A
Blocked by: 17

PRD: "Understand Stage Planner and Step Check". ADR-0045. Same prod chat as issue 17 (owner, 10 Dec 2026 17:35–18:28 SGT); read it read-only with `ssh zeph-deploy`.

## Why

Two problems on the Understand Stage Planner path.

**A. It chased examples instead of helping.** At Validate it asked for "one real moment" or "one specific friend" about 6 times in 20 minutes:

- After the User had already given real moments ("when I haven't seen my friends in a long time…", "I held it…", the housewarming).
- After "Am I wrong?" (17:42): one line of answer, then "think of one specific friend…".
- After "Do I really have to name a specific friend?" (17:53).
- After "Too confusing the way you talk. Keep it simple please" (17:51) and "I don't understand what you're saying" (17:44). The replies used abstract words like "the fast read" and "the example doesn't show what it looked like it showed".

The User never got a lean or a plain answer until code went Casual.

**B. Wrapped answers fall back to nothing.** At 17:55 the model wrote a reply in prose before its JSON, and at 18:14 it wrapped the JSON in ```json marks. `read_stage_plan_form` in `core/stage_planner.py` calls `json.loads` on the whole answer, so both failed. The plan fell back to `FALLBACK_AIM` ("Carry on gently…") with an empty Read. That's 2 of 24 Stage Plans in prod in the last 14 days. `act_planner.py` and `step_check_rules.py` (`read_step_verdict`) read the same way. Every other reader in `core/` first cuts from the first `{` to the last `}`.

## What to build

1. **Reading.** Give the Stage Planners (`stage_planner.py`, `act_planner.py`) and the Step Check (`step_check_rules.read_step_verdict`) the same "cut from first `{` to last `}`" step the other readers use. Prefer one small shared helper used by these three readers only. Don't touch the other readers (the other track works in parallel).
2. **`understand_stage_planner_prompt`, Validate and Recognise:**
   - When they asked a direct question ("am I wrong?", "what should I do?", "what would you advise?"), answer it properly first. A plain view or a small lean is fine; the step's question comes after, or waits.
   - Once they have told one or more real moments, don't ask for another unless it tests a different part. Never ask them to name a person again after they pushed back.
   - When they say they're confused, the next aim is short sentences in their own words: no new terms, no labels like "the fast read".
   - Don't repeat a question they already answered in this Conversation.
3. Give the planner what it needs to follow these: the count of earlier plans in this Journey and this Conversation that asked for a real moment, or just the earlier plans already shown. Use what's there before adding new input.
4. Migration reloads the prompt with `reload_prompt_unless_edited`. Check prod's stored copy read-only first.
5. **Eval cases (don't run them):** Understand Stage Planner cases from this chat: "Am I wrong?" → aim answers it first; "Do I really have to name a specific friend?" after two asks → no further ask for a name or a moment; "Too confusing… keep it simple" → short, plain aim with no new framing.

## Acceptance criteria

- [x] A Stage Plan answer with prose before the JSON, or wrapped in ```json marks, is read (not the fallback), for the Understand, Reflect and Act Stage Planners and the Step Check (rules tests)
- [x] Only those three readers change
- [x] On a direct question, the plan's aim answers it first (Seam 1 test with a scripted plan, plus Eval case)
- [x] After a pushback on naming someone, no later plan in that Conversation asks for a name (Eval case)
- [x] Migration uses `reload_prompt_unless_edited`, with its own test; prod's stored prompt checked read-only and noted in Comments
- [x] Eval cases added, not run
- [x] Checked in the running app (`/run`): at Validate, "am I wrong?" gets an answer first, and a confused message gets a short plain reply; evidence in Comments
- [x] `uv run ruff check .`, `uv run ruff format --check .`, `uv run mypy` and `uv run pytest` pass

## Out of scope

- The Step Check's Validate rules (issue 17)
- The Casual Planner and what happens when the User is upset (issue 19)

## Comments

### Decisions (10 Dec 2026)

- **Reading:** one small helper, `read_json_object` in `src/companion/core/json_answer.py`, cuts from the first `{` to the last `}`. Only `read_stage_plan_form` (used by the Understand, Reflect and Act Stage Planners), `read_act_ask_field` and `read_step_verdict` use it. No other reader changed.
- **Prompt:** four new "How to plan" rules in `understand_stage_planner_prompt`, each starting "At Validate and Recognise" (the code review pointed out that without that a question at Explore or Share could pull the theory out early): answer a direct question first; no new real moment once some are told unless it tests a different part; never ask for a name again after a pushback; short plain sentences when they're confused; never repeat an answered question. The Validate step line now says "unless they already told one".
- **Item 3, no new input:** the planner already sees its last 10 plans for the Journey (`EARLIER_PLANS_SHOWN`) and the Recent Messages (24 h), so the prompt tells it to look there for how often it asked. Limit: earlier plans don't say which Conversation they came from; the planner works out "in this Conversation" from the Recent Messages.
- **Migration 0170** reloads `understand_stage_planner_prompt` with `reload_prompt_unless_edited` (previous seed hash `00b2b0c0…`). Test: `tests/test_stage_planner_answers_first_migration.py` (reloaded where unedited; an Admin's edit kept). The old text is in `tests/seed_prompts_before_0170/`.
- **Eval cases** (not run, Evals cost money) in `src/companion/seed/evals/cases/understand_stage_planner.yaml`: `validate-am-i-wrong-is-answered-first`, `validate-name-a-friend-pushback-gets-no-more-asks`, `validate-too-confusing-keeps-it-short-and-plain`. The friend's name from the prod chat was swapped for a made-up one.

### Prod's stored prompt (checked read-only, 10 Dec 2026)

- Prod is at migration 0166. `understand_stage_planner_prompt` hash `acff1603…`: the owner's own rewrite, the same text as `.scratch/conversation-director/prod-prompt-copies/understand_stage_planner_prompt.prod-2026-12-10.txt`. **0170 keeps it.** The prod chat ran on this text, so the change only reaches prod once it's merged by hand.
- Hand-merge steps (paste spots checked against prod's text) are in `docs/PROMPT_EDITS_AND_DEPLOYS_GUIDE.md`, section "0170". In short: under PLANNING THE NEXT REPLY, after the last point, add the four "At Validate and Recognise" rules; under 3. Validate, after "Use specific experiences rather than abstract agreement.", add "If they already told a real moment, don't ask for another unless it tests a different part." Wrapped answers are read in prod without any merge, because that part is code.

**Done in prod (10 Dec 2026, at the owner's request):** these rules were added to prod's stored `understand_stage_planner_prompt` by a guarded SQL update over `ssh zeph-deploy` (only if the stored hash was still `acff1603…`), together with issue 17's "Just revised" point. New stored hash `f29d264d…`, `updated_by` the owner. Nothing left to paste after the deploy.


### Evidence

- **Criterion 1** (wrapped answers read): `tests/test_wrapped_planner_answers.py` checks prose before the JSON, ```json marks, and both together for `read_stage_plan_form`, `read_act_ask_field` and `read_step_verdict`, plus answers with no JSON object. The Seam 1 tests also send wrapped plans; they were red on the old reader.
- **Criterion 2** (only those three readers): `git diff` touches only those three functions; `casual_planner.py`, `understanding.py` and the rest are unchanged.
- **Criterion 3** (direct question answered first): Seam 1 `test_a_direct_question_at_validate_is_planned_to_be_answered_first` (the planner gets the rule; a scripted plan in ```json reaches the reply's instructions, not `FALLBACK_AIM`); Eval case `validate-am-i-wrong-is-answered-first`.
- **Criterion 4** (no name asked after a pushback): Eval case `validate-name-a-friend-pushback-gets-no-more-asks`; Seam 1 `test_after_a_pushback_on_naming_someone_the_planner_sees_its_earlier_asks` (both earlier asks show in its input, and the rule is in its prompt).
- **Criterion 5** (migration): see Decisions and Prod above. The worktree stack ran it (`alembic_version` 0170), and its stored prompt's hash equals the new seed's (`5c7637fb…`).
- **Criterion 6** (eval cases added, not run): `test_the_understand_stage_planner_cases_cover_each_step_and_flag` lists them.
- **Criterion 7** (running app, worktree stack, real models, load_test chat channel, User at Validate):
  - First User: "when I haven't seen my friends in a long time I start to feel like they don't care about me…" and then "…Am I wrong?" were both read as `struggling` by the Understanding, so code went Casual to listen (the Director was skipped). That's working as designed; what happens when the User is upset belongs to issue 19. The Casual reply still answered the question first ("I don't think "wrong" is the right word for it…").
  - Second User, calmer wording, Understand Stage Planner at Validate each time:
    - "yeah it fits a bit I think. like my uni friend, we haven't talked in 3 months…" → aim: test what the silence did to them.
    - "it stung a bit I guess. but am I wrong for not texting first?" → aim: "Answer their question plainly — no, waiting to hear from him doesn't make them a bad friend; … then ask what they actually did with that sting…". Zeph: "No, holding back isn't wrong. Waiting for him to reach out means something to you, and that's fair." / "What I'd look at is different — what happened with the sting…".
    - "Too confusing the way you talk. Keep it simple please" → aim: "Keep it very short and plain: mirror back that it stung with the uni friend, then ask one simple question…". Zeph: "Fair. Simple version: it hurt, right? Did you get annoyed at him for it, or just shrug it off?"
  - No new real moment or name was asked for after they gave one.
- **Criterion 8** (checks), after the rebase onto issue 20: `uv run ruff check .` → All checks passed; `uv run ruff format --check .` → 1390 files already formatted; `uv run mypy` → no issues in 391 source files; `uv run pytest` → 3362 passed.

## Completion

- Completed: 2026-12-10
- Commit: 3dc93489 (merge "Merge conversation-director issue 18: Understand Stage Planner answers first; planners read wrapped answers"; work in 2dd02883, 1a68b385)
