# 09 — Slow whole-app tests build their starting state directly

Status: ready-for-agent

## Parent

Found in `05-full-suite-3x-slower.md` (11 Dec 2026): `test_act_steps.py` is the slowest file (653s summed, 18-58s a test). Its tests reach the Act step by chatting through 8+ messages, each running the whole reply path.

## Plan

Pilot on `tests/test_act_steps.py`: write the starting state (User, Journey at the Act step, its earlier steps) straight into the database, then run only the step under test through the app. Keep every test's checks the same. Report before doing other files.

## Acceptance criteria

- [ ] `test_act_steps.py` summed time before and after recorded here
- [ ] Same number of tests, same checks, all pass
- [ ] ruff, ruff format, mypy pass

## Comments
