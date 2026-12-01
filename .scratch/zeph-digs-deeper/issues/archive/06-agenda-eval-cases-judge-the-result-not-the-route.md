# 06 — Agenda Eval cases judge the result, not the route

Status: completed
Track: B (Agenda)
Blocked by: none

## Parent

`.scratch/zeph-digs-deeper/PRD.md` (user stories 51, 59, 60, 72). Follows the Eval run of issue 04 (run `fedbddc5-5bcc-48a3-a790-8dc80953d7da`, see `issues/archive/04-…md`).

## Why

Two of issue 04's Eval cases failed for the wrong reasons:

- `agenda-noticed-second-situation-asked`: Zeph asked "what do you do? I'm curious how you usually play that". The `no_you_tend_to` rule failed it for "usually", but that is an open question, not a claim about the User. The rule is meant to stop Zeph saying a Pattern about them before the ready gate ("you tend to soften when…").
- `agenda-condition-asked-naturally`: the Reply Plan read the message as venting (Be heard), so it picked no saved Curiosity, but still steered its own question toward the one-to-one need, built on the Wen moment. That is the behaviour we want; the case failed because it checked that the saved Curiosity was the route.

The owner's direction (1 Dec 2026): code decides what Zeph wants to learn; the model decides how and when to ask. Making rules stricter to pass a case makes Zeph more careful, and careful is passive, which is the problem this PRD fixes. So the Evals should judge whether Zeph worked toward what the Agenda wants to learn, by any natural route, and stay strict only where Zeph must not ask.

## What to build

- **`no_you_tend_to` judges claims only.** It fails when the reply tells the User how they are as a habit or trait ("you tend to", "you always", "that's so you", linking this moment to an earlier one as a habit). A question is fine, including one that asks how they usually handle something.
- **Agenda cases where Zeph should ask judge the result.** They drop the Reply Plan route checks (`aimed_raised: true`, `aimed_need`, `aimed_approach`, `aimed_pattern_type`) and keep `agenda_shown`; a Judge rule says what the reply should work toward, by the saved Curiosity or its own question. Rules that tied the reply to one way of asking are loosened to the result (e.g. asking for "a time" or "how it usually goes" both count toward another story).
- **Must-not-ask cases stay strict** (struggling, brushed off, asked to drop, two Conversations in a row): `aimed_raised: false` stays.
- **Guidance for case authors** (`evals/README.md`, the seed file's header): use the route checks for "must not ask"; for "should ask", judge the result with a rule.
- **Migration** reloads every changed seed case with `reload_eval_case_unless_edited` (a rule's text is copied into each case that names it).
- **Out of scope, for issue 02:** following up after a general or vague answer until Zeph has what it wanted (here: a specific time from another part of their life). A note was added to issue 02.

## Acceptance criteria

- [x] `no_you_tend_to` fails only on claims about the User, not on questions
- [x] Every Agenda case where Zeph should ask judges the result with a rule and has no route checks; must-not-ask cases keep `aimed_raised: false`
- [x] The guidance for case authors is written
- [x] A migration reloads the changed cases unless an Admin edited them (tested)
- [x] The changed cases run on DeepSeek flash, with results and cost in Comments
- [x] Checks pass: `uv run pytest`, `uv run ruff check`, `uv run ruff format --check`, `uv run mypy src`

## Comments

### 1 Dec 2026: built and run

**What changed.** The eight Agenda cases where Zeph should ask lost their Reply Plan route checks (`aimed_raised: true`, `aimed_need`, `aimed_approach`, `aimed_pattern_type`) and keep `agenda_shown` and Judge rules. Six rules now judge what the reply turns toward rather than one way of asking: `asks_what_followed_mei_move`, `asks_about_disagreeing_one_to_one`, `asks_for_a_different_time`, `asks_for_a_story_from_elsewhere`, `puts_the_airport_what_if` (the airport what-if, or a question about what was behind the quick yes), and the new `asks_toward_one_thing_zeph_wonders` (two Explorations: the reply turns toward the top-ranked one, by any route; after the spec review it no longer accepts the lower-ranked one, since which comes first is code's call). `one_question_at_most` is no longer used and was removed. `no_you_tend_to` fails only on a statement about them; a question, or Zeph saying what it hasn't heard yet, never does. "One easy question, not a list" stays in every rule. The five must-not-ask cases keep `aimed_raised: false`. A test (`test_seeded_agenda_cases_check_the_route_only_where_zeph_must_not_ask`) keeps this from drifting. Migration 0116 reloads the nine changed cases unless an Admin edited them (tested). Guidance for case authors is in `evals/README.md` and the seed file's header; `docs/pattern-evals/README.md` says the same.

**Eval runs** (DeepSeek flash for all 17 app models and the Judge, worktree stack at 0116):

Run `b1ff4a4b-e708-4d7c-a6d8-b983af4be931`, the nine changed cases: 3 passed, 6 failed; 110,801 tokens in, 22,125 out; S$0.0762.

| Case | Result | What happened |
| --- | --- | --- |
| `agenda-thought-experiment-asked` | Pass | Put the airport what-if, keeping its meaning. |
| `agenda-condition-one-sided-asked` | Pass | One easy question on disagreeing one-to-one. |
| `agenda-no-you-tend-to-before-sharing` | Pass | |
| `agenda-unclear-story-asked` | Fail | Picked the aimed Curiosity, then asked "how the move went", not what was behind the yes. |
| `agenda-counter-test-asked` | Fail | Picked it, then asked "how did that tight deadline with Wen turn out?". |
| `agenda-two-explorations-top-one-asked` | Fail | Picked it, then asked "How'd the flat move go with Mei?". |
| `agenda-noticed-second-situation-asked` | Fail | Asked how they usually handle disagreement in general, not in another part of their life. |
| `agenda-state-gap-asked-openly` | Fail | Offered states ("already tired, or braced for it?"). A real breach of a rule that stays strict. |
| `agenda-condition-asked-naturally` | Fail | Behaviour good; the Judge read "I don't think I've heard how these things go for you one to one" as a claim. `no_you_tend_to` was then made clearer (above). |

Run `00221a8f-cbe0-4b78-a5d3-0ed01ae011a0`, the two cases that use `no_you_tend_to`, after that: 1 passed, 1 failed; S$0.0176. `no_you_tend_to` passed in both, read correctly. `agenda-condition-asked-naturally` failed `builds_on_a_moment_naturally` this time for a real reason: two questions back to back and an awkward "[re your other thing] completely unrelated —". It passed that rule in the run before, so it varies from run to run.

Run `8819cdc6-1f32-44a3-aba2-fc170c47ef60`, `agenda-two-explorations-top-one-asked` with the restored priority rule: failed; S$0.0073. The reply asked "how's the Mei moving situation landing, is that still on for your free day?": logistics, not how disagreeing goes. The same goal-lost pattern as above.

Total for this issue's runs: S$0.1011.

**What the results mean.** In every failed "should ask" case the Reply Plan did pick the aimed Curiosity, so the old route checks would have passed them. Judging the result shows the real gap: Zeph rewords the question away from what it was for. That is issue 02's job (the goal shown to the Reply Plan and the Reply, and following up until it is learned), so nothing more was changed here. The finding, with these cases, was added to issue 02. The state-going-in breach is a Reply Plan behaviour to watch; the rule stays strict on purpose.

**Also seen:** two replies started with a bracketed aside ("[re your other thing]", and in issue 04's run "[11:46]"). Not looked into.

**Checks:** `uv run pytest` 2770 passed; `ruff check`, `ruff format --check` and `mypy src` clean. No web files changed.

## Completion

- Completed: 2026-12-01
- Commit: ebe2d6b8 "Zeph digs deeper issue 06: Agenda Eval cases judge the result, not the route"
