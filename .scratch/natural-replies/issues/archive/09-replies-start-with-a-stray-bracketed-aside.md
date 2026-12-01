# 09 — Replies sometimes start with a stray bracketed aside

Status: completed

## Symptom

Some of Zeph's texts begin with a bracketed tag that a person would never write, and the User sees it as part of the message:

- `[11:46] The noodles sound like the right call.` and `[11:52] What's she like in that kind of moment? Does she take it badly if someone pushes back?` (a time in brackets)
- `[re your other thing] also, completely unrelated — was there a time recently where you disagreed with someone you care about, just the two of you? Curious how you handled it.` (a note in brackets)

Expected: plain texts with no bracketed prefix. Impact: wrong output the User sees; it reads as a bot and breaks the natural texting feel. No crash or error is logged. The owner has seen it in production too (1 Dec 2026).

## Repro

Not deterministic; it shows up in some replies, not most.

- **Worktree `/run` for zeph-digs-deeper issue 04 (1 Dec 2026):** real app, every model DeepSeek flash (`deepseek/deepseek-v4.1-flash-1017`), chat channel on the logging adapter, messages posted to `/telegram/webhook`. Two of about ten replies started with a bracketed time (`[11:46]`, `[11:52]`), both in a Conversation that had been going a few messages. Their text is in that stack's `conversation_messages` (the worktree is torn down, so it is gone now).
- **Eval run `00221a8f-cbe0-4b78-a5d3-0ed01ae011a0`** (Understanding, case `agenda-condition-asked-naturally`, DeepSeek flash): the third text began `[re your other thing]`. The Case Result keeps the full trace on the Dashboard.
- Production: the owner saw it; no example saved yet.

What the models are given, for whoever diagnoses it: the transcripts in the Understanding and Reply Plan inputs write each message as `[13 Nov 2026 18:30] Person: …` (see `natural-replies` issue 07). Not checked whether that is the cause.

## Acceptance criteria

- [x] The bug no longer reproduces (a reply never starts with a bracketed time or note)
- [x] A test covers the fixed behaviour
- [x] Checks pass: `uv run pytest`, `uv run ruff check`, `uv run ruff format --check`, `uv run mypy src`
- [x] Checked in the running app (`/run`) before being ticked

## Comments

### Diagnosis (1 Dec 2026)

**Feedback loop:** the three texts from the Symptom, run through the reply's clean-up (`split_into_messages` then `link_to_texts` in `src/companion/core/response_composition.py`). Before the fix all three came out unchanged, bracket and all (red); deterministic, under a second.

**Hypotheses, ranked:**

1. *Short time copied from the history.* The reply model sees every message, its own included, start with `[1 Dec 2026 11:40]` and sometimes writes a shortened `[11:46]`. The existing clean-up only took out the full-date form. Confirmed: the loop showed `[11:46]` passing through untouched.
2. *The `[re N]` marker misused.* The response prompt teaches `[re 2]` to reply to a text; the model wrote words instead of a number (`[re your other thing]`), and the marker pattern only matches digits, so it went out as text. Confirmed the same way.
3. *Leak from the Understanding's guidance* (its transcripts use `[time] Person:`). Not needed: both seen shapes sit at the very start of a text and are explained by 1 and 2.

**Fix:** one rule in `link_to_texts` (`LINE_START_TAGS`): every bracketed tag at the start of any line of a text is taken out, after the `[re N]` marker among them is read. It covers times (short or full date), notes, stray numbers like `[2]`, a time before or after the marker, and a time on a text's second line. A markdown link like `[this](https://...)` is kept. The old full-date-only strip in `split_into_messages` is gone; this rule covers it. The model may still write a tag; it just never reaches the User.

**Code review** (standards + spec): no standards broken. Both reviews found that a time *before* the marker (`[11:46] [re 1] text`) lost the reply link, the spec review also found a short time on a second line got through and a leading markdown link would be cut. All three fixed and added to the test.

**Regression test:** `tests/test_replies_to_a_text.py::test_a_bracketed_aside_at_the_start_of_a_text_never_reaches_the_user` — webhook in, scripted model reply with `[11:46]`, `[re your other thing]`, `[re 1] [11:52]`, `[11:53] [re 2]` with a second line starting `[11:53]`, `[2]` and a markdown link; checks exactly what the chat channel sends. Red before the fix, green after. `tests/test_time_context.py` updated for the moved full-date strip.

**Running app** (worktree stack, real DeepSeek flash models, chat channel on the logging adapter, texts posted to `/telegram/webhook`, raw reply read from the developer model-call logs):
- Natural run, 12 texts: the model started 5 of 8 logged replies with a copied `[1 Dec 2026 13:32]`-style stamp (confirms hypothesis 1: it imitates the history's tags). 0 of 13 sent texts started with `[`.
- Forced run on the final code (response prompt told to start every text with `[11:46]` and a subject change with a `[re …]` note), 4 texts: all 4 raw replies started with a tag, e.g. `[1 Dec 2026 13:40] [re the visit] Next Tuesday, or today?…`. Sent: `Next Tuesday, or today?…`. Over both runs, 0 of 28 sent texts contain `[` anywhere; no errors in the backend log.
- Not seen live: the model always wrote the full-date form, never the short `[11:46]`; that form is covered by the test.

**Scope:** replies only. Check-in texts come from a separate JSON decision and were not seen with this; not changed.

**Checks** (final code): `uv run pytest` 2771 passed; `uv run ruff check .` all passed; `uv run ruff format --check .` 846 files formatted; `uv run mypy src` no issues.

## Completion

- Completed: 2026-12-01
- Commit: af157c9e (Natural replies issue 09: bracketed tags never start a reply text)
