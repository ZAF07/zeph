# 08 — Fewer database calls per reply

Status: ready-for-agent

## Parent

Found in `05-full-suite-3x-slower.md` (11 Dec 2026): one reply makes about 300 database calls. In tests, 10 workers queue on one Postgres; in prod, many Users at once would.

## Plan

1. Count database calls per reply, grouped by the code that makes them (send one message, count statements).
2. Fix the worst few: the same read repeated within one reply, or one query per row where one query would do.
3. Keep behaviour the same; existing tests must pass unchanged.

## Acceptance criteria

- [ ] Calls per reply before and after recorded here, with the top callers
- [ ] A test that fails if calls per reply climb back above the new count
- [ ] Every related test passes; ruff, ruff format, mypy pass

## Comments
