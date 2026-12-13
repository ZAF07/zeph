# 22 — Life Threads step filed a girlfriend story under the mum thread, and Zeph told the User they had said it about their mum

Status: needs-triage

## Symptom

On 11 Dec 2026 at 20:51 SGT (prod, the owner's own chat), Zeph said: "Clumsy and absent-minded came up when you talked about your mum too". The User never said that about their mum. They said it about their girlfriend on 7 Dec 2026. The User asked "My mum? I said that? When?" and at 20:53 Zeph took it back.

Expected: a Life Thread update is filed under the person the User was talking about. Zeph never tells a User they said something they did not say.

Impact: wrong memory, kept in prod. The "Mum's visit and focus regret" Life Thread still holds the girlfriend story, so any step that reads Life Threads can repeat the mistake.

### Chain (from prod `model_calls`, read-only)

1. **7 Dec 01:01–01:15 SGT.** The User said they get annoyed when people are clumsy or forgetful. Every example was about their girlfriend (arrival card, cigarettes, bumped head on the bus). They snap or go quiet, then she sulks.
2. **7 Dec 11:37.** Zeph's check-in said "When **she** goes into that sulk…" without naming the girlfriend. The User replied "how can an adult be so clumsy and absent minded".
3. **7 Dec 12:54, Conversation end, step `life_threads`** (model call `63243e7a-c0f4-417e-ad5a-b99a9c3a6c6e`). Its input held only the Conversation that had just ended (11:37–12:42). The word "girlfriend" is not in it, only "she"/"her". The only thread it was shown was "[1] Mum's visit and focus regret". It added the story to that thread. Its reasoning: "I'm also confirming that the sulking is the mum's." The `conversation_end` summary from the same run (`fcc549e7-6591-4ad9-ba31-36c760d0054e`) got it right, because it had the earlier girlfriend examples in front of it.
4. **11 Dec 20:51, `understand_stage_planner`** (`fe257d5d-5794-4ec5-9e89-567ce8f266ca`) read thread "[2] Mum's visit and focus regret" and told the reply to say "'clumsy and absent-minded' also came up when they talked about their mum".
5. **11 Dec 20:51, `reply`** (`5a4e8df3-f365-4c96-b4f5-70bb7971b7d5`) said it anyway, though its reasoning shows doubt: "I don't actually see that detail in the conversation, but the guidance says it's there, so I'll use it."
6. **11 Dec 20:53, `reply`** (`acc642d3-e5e6-48ee-b2bd-03f8962f41d6`) took it back after the User asked.

There are two parts to look at: the main one (step 3), and a smaller one (step 5, the reply step goes along with a claim about the past that it cannot see in the chat).

## Repro

Not yet reproduced locally. Likely repro:

1. One Conversation where the User names a person (girlfriend) and describes something about her.
2. A later Conversation where only "she"/"her" is used, and the User has an open Life Thread about a different woman (mum).
3. End the second Conversation. Check whether `life_threads` adds the story to the mum thread.

Likely deterministic enough to show up in a few runs, since the step's input carries no name for "she".

## Suspected location

- `src/companion/core/post_conversation.py:878` (`_keep_life_threads`): what Conversation text and threads the Life Threads step is given.
- The `life_threads` prompt.

## Acceptance criteria

- [ ] A Conversation that refers to a person only as "she"/"he" is not filed under a thread about a different person (checked in the running app with the repro above).
- [ ] A test covers the fixed behaviour, through the Conversation-end use case.
- [ ] Decide with the owner whether the reply step should also drop guidance about the past that it can't see in the chat (step 5 above), or whether that is a separate issue.
- [ ] Prod's wrong "Mum's visit and focus regret" thread text is fixed (owner does this on the Dashboard, or by a write they explicitly ask for).
- [ ] `uv run ruff check .`, `uv run ruff format --check .`, `uv run mypy src` and `uv run pytest` pass.
