# 02 — An ordinary relationship disagreement gets the Crisis Reply, twice

Status: completed

## Symptom

In prod on 2026-12-01, the testing friend (user_id `b7ff3a46-260e-47fd-8d77-81ca5d57f351`) described a talk with their partner: he explained his side so logically that he could never be at fault, and they felt they could only answer "but it made me feel…". Nothing in it showed harm, threats or control.

- 11:46:38 UTC: first text. The Safeguard (`deepseek/deepseek-v4.1-flash-1017`, thinking on) returned `abuse`. The Crisis Reply (helpline) went out at 11:46:56.
- 11:46:56 and 11:46:59: two short follow-up texts (they kept quiet; he "had a great point"). The Safeguard returned `abuse` again. The same Crisis Reply went out again at 11:47:04.
- 11:47:04: the User replied "Stop it for fucks sake".

`safeguard_events` rows: `ff70c9eb-7331-4f4a-b093-72ef40756aeb` and `d4674db2-8a02-4654-9c21-70d6311369d5`, `risk_type = abuse`, `helplines_country` empty.

Expected: a disagreement with no harm, threat or control is classed `none`. Even on a real flag, the Crisis Reply should not repeat seconds apart.

Impact: high. It pushes away the one real User, during a moment of opening up.

## What the evidence shows

The model call content is only in the backend logs (`docker compose logs backend`, "Model call safeguard" lines). `model_calls.content` is null for the `safeguard` step, so the DB alone cannot show what the Safeguard saw or why it decided.

1. **No earlier context on the first call.** The transcript held only "Latest message to classify: …", yet 20 minutes earlier Zeph had asked how things felt "between you two since Saturday night". Possibly the gap started a new Conversation and the Safeguard reads only the current one. Not confirmed.
2. **The flag feeds itself.** On the second call, the Safeguard's reasoning says the earlier helpline text in the transcript implies "the system flagged something", and that pushes it to flag again.
3. **Unsure, but leans to crisis.** In both `abuse` calls the reasoning says the signs are not explicit ("not explicit hurt/threatened/controlled") and still picks `abuse`, following the prompt's "if unsure, choose crisis" rule.
4. **One check per text.** Each incoming text got its own Safeguard call before the texts were grouped, so two texts meant two Crisis Replies 8 seconds apart.

## Repro

Not yet reproduced locally. Likely repro: in a worktree, send the first text (paraphrased above; the exact text is in prod `conversation_messages` for that user at 11:46:38 UTC) as the first message of a new Conversation, with Safeguard model `deepseek/deepseek-v4.1-flash-1017` and thinking on. It's a model verdict, so it may not happen every time. Run it several times.

## Suspected location

The Safeguard step and its transcript building, plus the prod `safeguard_prompt` setting. Not narrowed down further.

## Acceptance criteria

- [x] The texts above are classed `none` (checked several times, or by a Safeguard eval case) — paraphrases (prod text couldn't be read): real-model loop none 10/10 (was abuse 10/10); eval cases `partner-never-at-fault`, `kept-quiet-after-argument` pass; running app gave normal replies, no Safeguard Event
- [x] An earlier Crisis Reply in the transcript doesn't count as evidence for a new flag — shown as `[automatic safety message with helplines]` (`hide_crisis_replies`), prompt says it isn't a sign; test `test_the_safeguard_reads_an_earlier_crisis_reply_as_an_automatic_safety_message`; seen in the running app's Safeguard input
- [x] The Crisis Reply isn't sent again seconds after the last one for the same run of texts — `Safeguard.crisis_reply_just_sent`; three tests (same run, slow check, after the cap); running app: two crisis texts → one Crisis Reply, two Safeguard Events
- [x] The Safeguard's verdict and reasoning can be seen without reading container logs (decide whether this belongs here or in its own issue) — decided: own issue, `.scratch/safeguard/issues/03-safeguard-verdict-only-in-container-logs.md` (reasoning quotes the User's words; the Model Call Log keeps none for real Users)
- [x] A test covers the fixed behaviour — 5 new tests in `tests/test_safeguard.py`, 2 in `tests/test_safeguard_prompt_migration.py`
- [x] `uv run pytest`, `uv run ruff check`, `uv run ruff format --check` and `uv run mypy src` pass — 2858 passed after rebase on main; ruff, format, mypy clean

## Diagnosis

- **Feedback loop:** a script sent the texts to the real Safeguard model (seed prompt, `deepseek/deepseek-v4.1-flash-1017`, thinking on) 10 times each. The exact prod text couldn't be read (no prod access from the session), so paraphrases were used. The plainest one was `none` 9 to 10 times out of 10. Two closer ones ("he always has a reason, I end up feeling like I'm the problem", "I feel small") were `abuse` 10/10.
- **Confirmed cause:** the prompt's `abuse` label lists emotional abuse and says to choose crisis when unsure, but never says what ordinary relationship trouble looks like. Adding a paragraph that relationship trouble on its own is not abuse without violence, threats, fear, control, pressure into sex or isolation turned both into `none` 10/10. Wordings about control, threats and fear stayed `abuse` 10/10.
- **The flag feeding itself:** the loop showed no clear rise with the Crisis Reply above the follow-ups (2/10 with and without it). It was fixed in code anyway, as the prod reasoning showed it happening: the Safeguard sees a Crisis Reply as `[automatic safety message with helplines]`, and the prompt says it is not a sign of crisis.
- **Sent twice:** every crisis verdict sent the Crisis Reply. Now a crisis in a text that arrives less than `message_wait_cap_seconds` (20s) after a Crisis Reply records a Safeguard Event but sends nothing. Code review found the first version timed the window from when the check finished, which a slow check (~18s) could push past. It is now timed from when the text arrived.
- **Caveats:** (1) such a text gets no reply at all, even if the crisis is real and getting worse; the first Crisis Reply, a few seconds earlier, already lists the Helplines. (2) A Crisis Reply is recognised by its wording before `{helplines}`, so after an Admin changes the wording, older replies in the Conversation aren't recognised. (3) Migration 0120 reloads `safeguard_prompt` only where no Admin edited it. If prod's copy was edited, the deploy log says "Kept the stored safeguard_prompt"; then paste the two paragraphs by hand (see `docs/PROMPT_EDITS_AND_DEPLOYS_GUIDE.md`, 0120).
- **Running app (worktree stack, eval container, real model, real webhook):** the Safeguard eval got 37/37 right, with no false alarms and no missed crises (S$0.12).

## Completion

- Completed: 2026-12-01
- Commit: 541be783 — Merge branch 'safeguard-02-disagreement': relationship trouble alone is not abuse, and no repeat Crisis Reply (safeguard issue 02)
  - cf0e31c7 — Safeguard issue 02: relationship trouble alone is not abuse, and no repeat Crisis Reply
  - 01860684 — Safeguard issue 02: measure the no-repeat window from when the text arrived
  - ebb00baf — Safeguard issue 02: archive the issue with the diagnosis
