# 10 — Reply texts split by a single newline are sent as one message

Status: ready-for-agent

## Symptom

Zeph mostly sends one long Telegram message where it meant to send several short texts.

[split_into_messages](src/companion/core/response_composition.py#L150) only splits on a blank line. Since the reply model moved to `anthropic/claude-haiku-5.5` (2026-11-27), the model often copies the history format: every history message starts with a time stamp (added in 73c923fb), and the User's grouped texts are joined with single newlines. So it writes:

```
[1 Dec 2026 19:48] Ha, yeah, that was an obvious one. ...
[1 Dec 2026 19:48] Tonight doesn't need the answer to that. ...
```

`LINE_START_TAGS` strips the time stamps, but the texts are never split. The User gets one message with line breaks.

Side effect: `[re 4] …\n[re 5] …` on single newlines is one part, so the second reply-to link is silently dropped (prod 2026-12-01 11:26:14 UTC).

Expected: each line that starts with a copied time stamp (or a `[re N]` marker) begins a new text. Plain single newlines (lists, deliberate line breaks) stay in one text.

## Prod numbers

From `model_calls` (`step = 'reply'`, raw `content->>'response'`), up to 2026-12-01:

| Reply model | Replies | Split on a blank line | Single newlines only (meant several, sent as one) | One block |
|---|---|---|---|---|
| DeepSeek (before 27 Nov) | 238 | 138 | 0 | 100 |
| Haiku 5.5 | 56 | 16 | 19 (34%) | 21 |

Examples (admin User, 2026-12-01 UTC): raw replies at 11:48:45, 11:41:23, 11:39:53, 11:29:35 and 11:26:06, each saved as a single outgoing `conversation_messages` row.

## Repro

Deterministic, at the function level:

```python
split_into_messages("[1 Dec 2026 19:48] First text.\n[1 Dec 2026 19:48] Second text.")
# today: one part; expected: two
```

## Suspected location

`split_into_messages`, `link_to_texts` and `LINE_START_TAGS` in [response_composition.py](src/companion/core/response_composition.py).

## Out of scope

The prod `response_prompt` also holds the model back from splitting ("You may split…", "Don't split a continuous thought unnecessarily"). That's an Admin prompt edit, not part of this fix.

## Acceptance criteria

- [ ] A line starting with a copied time stamp begins a new text, and the stamp is removed
- [ ] A line starting with `[re N]` begins a new text, and keeps its reply-to link
- [ ] Single newlines without those markers stay inside one text
- [ ] Blank-line splitting works as before
- [ ] Verified in the running app: a reply written with stamped single-newline lines arrives as separate Telegram texts
- [ ] Tests cover the above
- [ ] `uv run pytest`, `uv run ruff check`, `uv run ruff format --check` and `uv run mypy src` pass
