# 07 — The question rule compares with plans whose reply was never sent

Status: wontfix
Type: bug
Track: either
Found by: 05 (replay, 12 Dec 2026)

## Symptom

Two question-led Journey replies in a row reached the User, which the rule "never two question-led replies in a row on a Journey" (ADR-0050, issue 01) is there to stop.

`breaks_the_question_rule` (`src/companion/core/question_rules.py`) compares a new Stage Plan with the **newest saved** Stage Plan for the same Journey in the Conversation. When the User sends a burst of texts, a Stage Plan is saved for each text, even when its reply is superseded by the next text and never sent. So the rule can compare with an unsent plan that asked nothing, and let a second question through.

Impact: wrong behaviour, no crash. It happens whenever the User texts in bursts, which the owner does often. Merged to main; not yet on prod (prod at 0183 on 11 Dec 2026).

## Repro

Seen in issue 05's replay, Sonnet / Sonnet (worktree stack, 12 Dec 2026, Asia/Singapore). Setup steps are in issue 05's Comments, with `.scratch/knowledge-led-replies/replay/`:

| Plan made (SGT) | For text | Lead | asks_question | Reply sent? |
|---|---|---|---|---|
| 00:08:25 | "Thanks for the reminder Zeph! ❤️" | Get curious | true | yes: "…has there been a moment where someone didn't give you the attention or interest you were hoping for? And what did you do with it?" |
| 00:09:48 | "Nah I didn't send anything…" | Mirror | false | no (superseded) |
| 00:10:18 | "Gotta let them be who they are" | Offer a perspective | false | no (superseded) |
| 00:10:39 | "And accept them for who they are" | Mirror | true | yes: "…When you tell yourself 'I shouldn't be setting expectations on them', what happens to the disappointment?" |

The 00:10:39 plan was compared with the 00:10:18 one (no question), not with 00:08:25 (the last reply sent, which asked). Not deterministic with real models; a World test can script it: one sent question-led reply, then a burst where a middle plan asks nothing and the last asks.

## Suspected location

`breaks_the_question_rule` in `src/companion/core/question_rules.py` (takes `previous[-1]` of the saved Stage Plans), and whatever saves a Stage Plan for a superseded text.

## Acceptance criteria

- [ ] The rule compares with the latest Stage Plan whose reply was sent; a burst like the one above gets a reply that asks nothing
- [ ] A World test (Telegram webhook, real Postgres, `ScriptedChatModel`) covers the burst case, red before the fix
- [ ] The prod count `scripts/knowledge_led_replies_measures/2_question_led_journey_replies_in_a_row.sql` still reads right (it reads sent messages, so it should)
- [ ] `uv run ruff check .`, `uv run ruff format --check .`, `uv run mypy src` and the related tests pass

## Comments

- 13 Dec 2026 (journey-manager issue 05): moot. The owner rejected rule lists for Understand (ADR-0051), so issue 05 removed the "no two question-led replies in a row" rule and deleted `core/question_rules.py`. Reflect and Act were never held to it, so there is no code left to fix. Marked `wontfix` (merge c77077c8).
