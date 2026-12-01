# 10 — Reply texts split by a single newline are sent as one message

Status: completed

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

- [x] A line starting with a copied time stamp begins a new text, and the stamp is removed
- [x] A line starting with `[re N]` begins a new text, and keeps its reply-to link
- [x] Single newlines without those markers stay inside one text
- [x] Blank-line splitting works as before
- [x] Verified in the running app: a reply written with stamped single-newline lines arrives as separate Telegram texts
- [x] Tests cover the above
- [x] `uv run pytest`, `uv run ruff check`, `uv run ruff format --check` and `uv run mypy src` pass

## Comments

### Fix (1 Dec 2026)

**Change:** `split_into_messages` in `src/companion/core/response_composition.py` still splits on a blank line, and now also starts a new text at any line whose leading tags hold a copied time stamp (`[1 Dec 2026 19:48]`, short `[19:48]`, or with seconds `[19:48:02]`; `COPIED_TIME_STAMP`) or a `[re N]` marker (`starts_new_text`). `link_to_texts` then removes the tags and reads the marker as before; both share `leading_tags`. Other single newlines (lists, a markdown link at line start, `[re your thing]`, a stray `[2]`) stay inside one text.

**Decision:** a short `[11:53]` counts as a copied time stamp too, so issue 09's test case `[11:53] [re 2] glad she called\n[11:53] she ok?` now goes out as two texts (the reply-to link stays on the first). Updated that test's expectation. The spec review agreed this is the fair reading.

**Tests** (red before, green after): in `tests/test_replies_to_a_text.py` (webhook in, checks what the chat channel sends): `test_a_line_starting_with_a_copied_time_stamp_is_sent_as_its_own_text`, `test_a_line_starting_with_a_marker_is_sent_as_its_own_reply_to_that_text`, `test_single_newlines_without_a_marker_stay_in_one_text`, and the updated `test_a_bracketed_aside_at_the_start_of_a_text_never_reaches_the_user`. The issue's repro is `tests/test_time_context.py::test_stamped_lines_on_single_newlines_are_split_into_texts`.

**Code review:** Standards found no hard violations. Its suggestions were applied: reuse `REPLY_TO_TEXT_MARKER` instead of copying it, share a `leading_tags` helper, and rename the line-list variable. The Spec review found nothing missing. Not handled, and fine for now: stamps in other formats (`[Dec 1, 2026 19:48]`, `[7pm]`) are still removed but don't start a new text. A deliberate line starting `[10:30]` now splits, which should be rare.

**Running app** (worktree stack, reply model `anthropic/claude-haiku-5.5` via OpenRouter, chat channel on the logging adapter, texts posted to `/telegram/webhook`, raw reply read from `model_calls` for an Admin test User, sent texts read from `conversation_messages`):
- Natural, 2 Messages: Haiku used blank lines (one reply with `[re 2]`/`[re 3]`). Sent as 4 texts and then 2 texts, with no tags. Blank-line splitting works as before.
- Forced (response prompt, in the worktree DB only, told it to write 3 stamped texts on single line breaks): raw reply `[1 Dec 2026 20:21] [re 2] Oof, that's irritating. …\n[1 Dec 2026 20:21] It's the assuming that stings …\n[1 Dec 2026 20:21] Is the weekend already agreed, …` was sent as 3 separate outgoing texts with no stamps. 0 errors in the backend log.
- Not visible live: the logging channel doesn't record reply-to links, and outgoing rows don't store them. Splitting on `[re N]` with its link kept is covered by the webhook test.

The docs were updated: `docs/message-pipeline/README.md` item 22.

**Checks** (final code, after rebase on main 1cebb213): `uv run pytest` 2851 passed; `uv run ruff check .` all passed; `uv run ruff format --check .` 860 files formatted; `uv run mypy src` no issues.

## Completion

- Completed: 2026-12-01
- Commit: dae77fc8 (Natural replies issue 10: a stamped or [re N] line starts a new reply text)
- Merged to main: 29be04b1
