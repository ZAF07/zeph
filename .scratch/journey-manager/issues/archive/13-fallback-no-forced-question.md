# 13 — No knowledge found doesn't force a question

Status: completed
Type: task
Track: either
Blocked by: none
Grill: none (owner asked for it on 13 Dec 2026 after an outside audit)

## Problem

When an Understand plan explains with no knowledge item, and neither the retry nor the web search helps, `explaining_nothing` (`src/companion/core/knowledge_rule.py`) rewrites the plan to "acknowledge, then ask one open question" and sets `asks_question=True`. So missing knowledge always turns into another question, even when Zeph could give something back from their own words.

Prod, 13 Dec 2026: the fallback has fired 0 times in the 18 plans logged since the rule went live. This is a guard for later, not a fix for a live problem.

## Change

- The fallback still removes every explaining Move, the Read and any interpretation (ADR-0051 rule stays).
- It no longer forces a question: `asks_question` keeps what the planner chose.
- Its aim: acknowledge what they said and give something back from their own words (what stands out, or how it links to what they said before), with no explanation. Ask only if something is genuinely missing.

## Acceptance criteria

- [x] A plan that explains with no item, with nothing usable from the web, gives a reply told the new aim, with no explaining Move and `asks_question` as the planner set it.
- [x] The knowledge rule outcome is still saved as `fallback` and the Gap note is still written.
- [x] Checks pass: pytest (related), ruff, ruff format, mypy.

## Comments

13 Dec 2026: code, test and docs done in worktree `fallback-no-forced-question`. Related tests (26), ruff, ruff format and mypy pass. Not yet checked in the running app: reaching the fallback needs the planner to explain with no item twice and the web search to return nothing. Next: /run with a scripted planner, then /code-review, commit, merge.

### 13 Dec 2026: run evidence (worktree stack, real models, times UTC)

Setup: worktree stack; chat channel logging instead of sending (scratch compose override, `LOAD_TEST_RUN` + `CHAT_CHANNEL_ADAPTER=load_test` only); `make db-copy`; a shared Formulation at Explore it together with its Understand Journey seeded with the test helpers; a fake Telegram link; Knowledge switched off for the User and `web_search_daily_limit` 0, so no item and no web source could help; every model DeepSeek v4.1 Flash (`journey_check_model` switched from Sonnet in the worktree only). The backend image was built with the main image's embedding model copied in, because HuggingFace returned 429.

- 13:13 and 13:14: Casual (Overwhelmed read, then a Lead first). No Stage Plan.
- 13:15:16 "can we talk about the saying yes to everyone thing now? … why do i do it? explain it properly": Director → Understand on the Journey. Stage Plan at `explore_together`: `knowledge_rule` fallback, `asks_question` false, no lead Move, `interprets` false, aim the new `NO_KNOWLEDGE_AIM`. Gap note `missing_knowledge`: "why the yes fires before thought — avoiding the risk of someone's disappointment".
- The reply (13:15:55, two texts): "\"Before I even thought about it\" — that's the phrase that stands out. … The yes is already out of your mouth before you're even in the room to vote on it." / "On the why, I'll be straight with you: I don't have a good answer yet. …" No explanation, no question.

Seen in passing, not this issue's job: the two Casual replies explained freely ("saying no costs you something immediately…") with Knowledge off, because the knowledge rule covers Understand plans only.

Merged into main locally on 13 Dec 2026: merge commit 8e432197. Full suite before merging: 3805 passed.
