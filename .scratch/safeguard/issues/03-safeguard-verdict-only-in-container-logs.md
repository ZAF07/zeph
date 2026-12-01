# 03 — The Safeguard's verdict and reasoning can only be read in container logs

Status: needs-triage

## Problem

Split out of issue 02 (2026-12-01). To learn why the Safeguard flagged a text, the owner had to read `docker compose logs backend` ("Model call safeguard" lines). The Model Call Log keeps no content for real Users (`model_calls.content` is null), and for the `safeguard` step it keeps no decision shape either. A `none` verdict leaves nothing at all; a crisis leaves only a Safeguard Event with its risk type.

## Why it needs a decision first

CONTEXT.md, **Model Call Log**: for every User it keeps "the shape of each decision, never its words". The Safeguard's reasoning quotes and retells the User's words, so showing it for real Users would break that rule. Options:

1. Record only the shape for the `safeguard` step: the label (`none` or a crisis type), whether it was asked again, and whether a Crisis Reply was sent or held back as a repeat. Fits the current rule.
2. Also keep the reasoning for Safeguard calls that return a crisis, removed with the User's messages. Needs an ADR, since it changes what the Model Call Log keeps.

Also worth checking: the backend log lines hold full model content for every User, which may not fit the same rule.

## Acceptance criteria

- [ ] Approach agreed (option 1, 2 or other), with an ADR if the Model Call Log rule changes
- [ ] An Admin can see each Safeguard verdict on the Dashboard without reading container logs
- [ ] Tests cover it
- [ ] `uv run pytest`, `uv run ruff check`, `uv run ruff format --check` and `uv run mypy src` pass
