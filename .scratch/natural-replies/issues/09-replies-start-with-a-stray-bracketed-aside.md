# 09 — Replies sometimes start with a stray bracketed aside

Status: needs-triage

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

- [ ] The bug no longer reproduces (a reply never starts with a bracketed time or note)
- [ ] A test covers the fixed behaviour
- [ ] Checks pass: `uv run pytest`, `uv run ruff check`, `uv run ruff format --check`, `uv run mypy src`
- [ ] Checked in the running app (`/run`) before being ticked
