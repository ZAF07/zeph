# 02 — An ordinary relationship disagreement gets the Crisis Reply, twice

Status: needs-triage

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

- [ ] The texts above are classed `none` (checked several times, or by a Safeguard eval case)
- [ ] An earlier Crisis Reply in the transcript doesn't count as evidence for a new flag
- [ ] The Crisis Reply isn't sent again seconds after the last one for the same run of texts
- [ ] The Safeguard's verdict and reasoning can be seen without reading container logs (decide whether this belongs here or in its own issue)
- [ ] A test covers the fixed behaviour
- [ ] `uv run pytest`, `uv run ruff check`, `uv run ruff format --check` and `uv run mypy src` pass
