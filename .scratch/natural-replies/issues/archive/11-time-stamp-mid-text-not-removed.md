# 11 — A copied time stamp in the middle of a text is sent to the User

Status: completed

## Symptom

In production on 10 Dec 2026 at 17:45 (SGT), the owner's chat, Zeph sent:

> Fair — I was being vague. Let me say it plainer.[10 Dec 2026 17:44] You said two things back to back: you felt annoyed that they didn't ask about your life, then straight after, "these are not my friends." …

Expected: no time stamp. The reply prompt says the bracketed times are for the model only ("never write one in your reply"). Impact: wrong output the User sees; it reads as a bot. No crash or error is logged.

This is a gap left by issue 09 (archived). Its fix strips bracketed tags only at the **start of a line** (`LINE_START_TAGS`, used by `leading_tags`, `starts_new_text` and `link_to_texts`). Here the stamp came in the middle of a line, after a sentence, so it went out unchanged.

## Repro

Deterministic, no model needed:

```
uv run python -c "
from companion.core.response_composition import split_into_messages, link_to_texts
r='Fair — I was being vague. Let me say it plainer.[10 Dec 2026 17:44] You said two things back to back.'
print(link_to_texts(split_into_messages(r), []))
"
```

Output today: the text comes back with `[10 Dec 2026 17:44]` still in it.

Prod evidence: `conversation_messages` row sent 2026-12-10 09:45:13 UTC; its `reply` Model Call is in the same trace as the Director call at 09:44:59 UTC.

## Suspected location

`src/companion/core/response_composition.py`: `COPIED_TIME_STAMP` (line 53) is only checked against leading tags (line 186). Nothing removes it elsewhere in a text.

## Acceptance criteria

- [x] A copied time stamp (full `[10 Dec 2026 17:44]` or short `[17:44]`) anywhere in a reply text is removed, with the spacing around it left tidy (e.g. `plainer. You said`)
- [x] Brackets that aren't time stamps, and markdown links, are left alone
- [x] A test covers the text from the Symptom
- [x] Checks pass: `uv run pytest`, `uv run ruff check`, `uv run ruff format --check`, `uv run mypy src`
- [x] Checked in the running app (`/run`) before being ticked

## Comments

### 2026-12-10 — diagnosed and fixed (not yet checked in the running app)

- Confirmed cause: `link_to_texts` only removed tags at the start of a line (`LINE_START_TAGS`). `COPIED_TIME_STAMP` was only used to decide where to split texts, never to remove a stamp in the middle of a line.
- Fix: new `without_time_stamps` in `src/companion/core/response_composition.py`, run in `link_to_texts` after the line-start tags are removed. It turns a stamp and the spaces around it into one space and trims spaces at line ends.
- Tests in `tests/test_time_context.py`: the Symptom text (red before, green after), a short `[17:44]` stamp (red before, green after), and other brackets / markdown links left alone.
- Checks: `uv run pytest` 3308 passed; `ruff check`, `ruff format --check`, `mypy src` all clean.
- Next: `/run` check, then tick the criteria and `/post-implement`. Changes are on `main` in the main folder, not committed.

### 2026-12-10 — running-app check

Worktree stack (`natural-replies-11`), real reply model, chat channel on the logging adapter, developer model-call logs on. Admin run User seeded with SQL; the response prompt was given a test rule telling the model to put the time stamp right after its first full stop, with no space and no line break. One text posted to `/telegram/webhook`.

- Raw reply (model-call log): `…it wears thin after a while.[10 Dec 2026 18:26] What happened today, did something specific set it off?`
- Sent (`conversation_messages`): `…it wears thin after a while. What happened today, did something specific set it off?`
- No errors in the backend log. The short `[17:44]` form wasn't seen live; the test covers it.
- Checks on the branch (rebased on `main` at 02f69e36): `uv run pytest` 3308 passed; `ruff check`, `ruff format --check`, `mypy src` clean.

## Completion

- Completed: 2026-12-10
- Commit: 36f9b480 (Natural replies issue 11: a time stamp in the middle of a text never reaches the User)
