# 06 — Gap Match: casual chat fills Journey gaps

Status: completed
Track: B
Blocked by: 03, 04

PRD: "Gap Match and Gap notes". GRILL: Starting point, Q4, Q4a. ADR-0044.

## What to build

What the User says outside a Journey that fills one of its gaps is caught and kept.

- **Gaps:** for Understand, a Formulation's missing evidence and exploration questions. For Reflect and Act, the current step's goal and what's still missing.
- **After each reply,** for gaps not on the current Direction's Journey: code compares the User's latest messages with each gap by meaning (Admin-set bar). Only when one passes, a **Gap Match** call (its own prompt, model and log step) decides whether it's filled.
- **A filled gap writes a Gap note:** the gap, the quote, and its context (issue 04). It never moves a step or a status.
- **The next Understanding** is told "gaps filled since last message", and the Director is shown it as a reason to switch to that stage.
- At Conversation end, Gap notes are shown as evidence to the Observation, Formulation and Journey judging steps.
- Gap notes are removed with Delete My Data and Account Deletion.

## Acceptance criteria

- [x] Seam 2: the closeness bar decides whether the call is made (test).
- [x] Seam 1: a casual message that answers a Formulation's missing evidence writes a Gap note with its context; the next Understanding and Director calls are shown it.
- [x] A casual message near no gap makes no Gap Match call (test).
- [x] Gap notes reach the Conversation-end steps as evidence (test on what the scripted calls received).
- [x] The bar and the Gap Match model are Admin-set; its step shows in the Model Call Log.
- [x] `/run`: in casual chat, say something that fills a Journey gap; the next reply's Director picks that stage, and the log shows Gap Match.

## Blocked by

- 03
- 04

## Notes from issue 04 (8 Dec 2026)

Evidence with context is built (archive/04-evidence-keeps-its-context.md). Reuse it; don't make a second shape:
- `EvidenceContext` (the exchange and the note) and `ExchangeMessage` in `core/models.py`. A step outcome keeps it in `journey_steps.outcome_context` (JSON, a copy, so it outlives Message Retention).
- `core/journey_evidence.py`: `evidence_context_for(messages, quote, note, size)` builds it from the Conversation (it finds the User's latest message holding the quote word for word, else gives None, so it doubles as the word-for-word check); `describe_evidence(label, quote, context)` writes it for a model, or marks it "no context"; `WITH_CONTEXT` is the shared heading phrase.
- The size is the Platform Setting `journey_evidence_context_messages` (6). The model gives the one-line note itself, as Journey judging's `note` does.
- Gap notes are a new place to keep it: store the quote with its `EvidenceContext`, and test that Message Retention leaves it and Delete My Data and Account Deletion remove it, as issue 04 did.

## Comments

### What was built (8 Dec 2026)

- **Rules (Seam 2)** in `core/gap_rules.py`, plain code: `open_gaps`, `latest_user_texts`, `sentences_to_compare`, `gaps_passing_bar`, `read_gap_match_answer`, `is_new_note`, `notes_since_last_message`, `describe_gap_notes`.
- **Service** `GapMatcher` (`core/gap_match.py`), run at the end of `ReplyService.handle` once the reply is delivered, on the User's line of replies (so their next Message waits for it). A failure is logged, never sent.
  - Prompt `gap_match_prompt`, model `gap_match_model`, thinking `gap_match_thinking` (off by default), Model Call Log step `gap_match` ("Gap Match"), a "Gap Match" core service on Prompts & models (after Response composition).
  - Closeness bar `gap_match_closeness_percent` (60), Platform settings → Journeys.
- **Gap notes** in `gap_notes` (migration 0153, with its own test): Journey, its step, Conversation, the Direction record of the reply it came after, the gap's kind and text, the quote, and its `EvidenceContext` (exchange + note, issue 04's shape). Goes with its User, Journey and Conversation.
- **Next turn:** `filled_since_last_message` writes the notes tied to the Conversation's latest Direction record into the Understanding's and the Director's input. The Director prompt now says a filled gap is a reason to change to that Journey's stage (reloaded with `reload_prompt_unless_edited`).
- **Conversation end:** Observations see the Conversation's Gap notes; a Formulation being updated sees the newest 10 on its Journeys; Journey judging sees those on the Journeys it judges (prompt reloaded to say what they are). The shared writer is `core/gap_notes.py`.

### Choices made, for the owner to check

- **Reflect and Act gaps are the current step's goal only.** The spec also says "and what's still missing", but nothing stores that for a Reflect or Act step yet. Worth adding with issue 08/09 (the Stage Planners keep "what's missing").
- **Journey judging never judges a step because of a Gap note alone.** It is shown the notes only for Journeys it already judges. Judging a step Zeph never raised could give "brushed_off", which counts against the step and can pause it. So a Gap note on its own feeds Observations and Formulations, and switches the Director next turn, but doesn't move a step at Conversation end.
- **A Formulation is not updated because of a Gap note alone.** Its call still runs only with new evidence on its Pattern; the notes are shown when it does. The Observation step usually turns the same words into an Observation, which then reaches it.
- **Which Journeys are matched:** all not ended and not paused after a "no", except the Journey this reply worked on. That includes invited-not-started and brush-off-paused ones, since the words are still evidence. The Director's own rules still decide whether it may switch to them.
- **Compared sentence by sentence.** Comparing the whole Message lost the one sentence that filled a gap in the `/run` (see below), so each sentence of the latest texts (last 12) is compared and a gap counts as close as its closest sentence.
- **A reply that fails after part of it was sent** skips the Gap Match for that turn (it runs only after a whole reply is delivered).
- **"Since their last message"** is tied to the Direction record, not to times, so two quick replies or a frozen clock can't show a note twice or miss it.
- **No Eval set** was asked for. The `/run` showed the model needs firm wording to avoid filling a gap with words that only touch its topic; a Gap Match Eval would be worth adding before tuning the prompt more.

### Evidence

**Tests**
- Seam 2: `tests/test_gap_rules.py`, 20 tests: gaps per stage, the current Journey left out, ended and paused-by-no left out, latest texts, sentence split and its cap, **the closeness bar decides which gaps pass**, numbering, reading the answer, quotes not word for word refused, unknown numbers, one note per gap, duplicates, "since last message", the written notes.
- Seam 1: `tests/test_gap_match.py`, 14 tests on the running app with real Postgres and the scripted model:
  - a casual message answering a Formulation's missing evidence keeps a Gap note (kind, gap, quote, note, exchange, Direction record), the Gap Match call comes after the reply, and no step moves;
  - the next Understanding and Director are shown it (Journey, gap, quote, note, exchange), and only once;
  - **a casual message near no gap makes no Gap Match call**;
  - **the bar decides**: 100 → no call for the filling message, 0 → a call even for small talk;
  - the reply's own Journey is not matched; a made-up quote keeps nothing; a failed call keeps nothing and the reply still goes;
  - **Conversation end**: the Observation call, the Formulation update call and the Journey judging call each receive the notes;
  - Message Retention keeps them; Delete My Data and Account Deletion remove them;
  - the Admin sets the model, thinking and bar and the call uses them; the step is in `model_calls`; the core service lists its keys.
- Migration: `tests/test_gap_notes_migration.py` (starting values, prompts reloaded where unedited, kept where edited, downgrade).
- Web: the Platform settings row and the "Gap Match" step label (vitest).

**`/run`** (worktree stack 3020/8020, fresh database at 0153, real models and embedder, only the chat channel swapped: `CHAT_CHANNEL_ADAPTER=load_test`). An Admin User "Sam" seeded by SQL with a Formulation missing "What they fear would happen if they said no" and its Understand Journey at Explore.
- Small talk ("just got back from the gym, feeling good") → steps Safeguard → Understanding → Conversation Director → Casual Planner → Reply, **no Gap Match** (closest gap 0.43).
- First try at a filling Message ("…if i said no i'm scared he'd think i'm lazy…") → **no call**: the whole long Message was 0.58 against the gap, under 60. Measured: its key sentence alone is 0.65; casual Messages about 0.50; short casual texts up to 0.56. Fixed by comparing sentence by sentence (above).
- After the fix, in a new Conversation (the first was ended and processed by the scheduler, which also rewrote the Formulation's gaps): "my boss asked me to cover his saturday shift and i said yes before i even thought. if i said no i'd honestly be scared he'd think i'm not a team player" → reply, then **Gap Match** (3 gaps passed the bar). It kept a Gap note with a 6-message exchange.
  - The model filled "Has there ever been a time you turned something down at work, and what actually happened?" with "i said yes before i even thought", which doesn't answer it. **Prompt tightened** (each gap on its own; would these words already be their answer?). Re-run on the same input with the real model: 3/3 no fill. A clear answer ("my mates… i can never say no to them either" against "Whether saying no is hard with friends, family…") filled the right gap 3/3 and left the other alone. A partial answer filled 1/3: the prompt is cautious by design ("when unsure, leave it out").
- **Next reply** ("…it's not just him tbh, my mates ask me to help them move… i can never say no to them either"): the Understanding and the Director were both shown "Journey gaps their words filled since their last message" with the quote, note and exchange. **The Director picked Understand on that Journey**: "They're widening the yes-to-keep-approval pattern across boss and mates, fitting the Explore step of Journey 1." That reply worked on the Journey, so no Gap Match ran after it (as designed).
- **Conversation end** (Conversation aged 3 hours, scheduler ended it): the Observation call's input had the "Journey gaps their words filled in this Conversation" section with the note; the Formulation update call's input had "Gap notes on this Formulation". Journey judging didn't run (no Journey step raised in that Conversation); its input is covered by the Seam 1 test.
- **Message Retention:** message times moved back 400 days (retention 30); the scheduler deleted all 17 messages; the Gap note still held its quote, note and 6-message exchange.
- **Dashboard, signed in as an Admin (Playwright):**
  - Model call log: the 17:06 trace lists "Safeguard → Understanding → Casual Planner → Reply → Settings claim check → **Gap Match**"; the trace page has a "Gap Match" card (deepseek-v4.1-flash, thinking off, 639 in / 54 out, 789 ms).
  - Prompts & models: a "Gap Match" card, "After a reply · only when the User's words come close to a gap in a Journey the reply wasn't on", with Model, Thinking and the prompt.
  - Platform settings → Journeys: "Gap Match closeness bar" 60 % with its hint. No page errors.
- **Delete My Data / Account Deletion:** gave the signed-in run-check User a Gap note; `DELETE /api/me/data` with their own Clerk token → 204, their Gap notes 0, account kept; seeded again, `DELETE /api/me` → 204, User and Gap note gone.
- Cost: about 20 real model calls (two Conversation ends included) plus 9 direct Gap Match calls to check the prompt.

**`/code-review`**
- Standards: fixed the docstring order in `_close_enough`, the duplicated "Stage on name" label (`stage_label`), unclear names (`context_size`, `filled_gap`), a long `match` (note keeping split into `_keep_notes`), and the three Conversation-end steps importing the service just to write notes (now `core/gap_notes.py`). Left as they are: the one-line "optional section" in each input builder (each sits in a different place); passing the written notes as text to the Understanding and Director (writing happens once, in `describe_gap_notes`, and keeps those steps free of the repositories); `GapNote` copying the gap's fields (it is a snapshot on purpose).
- Spec: its findings are the choices listed above (Reflect/Act "what's missing", judging and Formulation only when they run anyway, which Journeys are matched, a partly sent reply). The `/run` criterion is now covered.

## Completion

- Completed: 2026-12-08
- Commit: caf05935 (merged to main by fast-forward and pushed, 8 Dec 2026). Work commits: 058ddece "Gap Match: casual chat fills Journey gaps…", f05f22be "Gap Match: compare each sentence… (found in /run)", 5b1a000e "Code review fixes…", d2e6f60a "Delete My Data test seeds a Gap note; issue 06 decisions and running-app evidence", caf05935 "Issue 06 done: evidence, archive, CONTEXT Gap Match and Gap note, handover note on issue 08".
