# 03 — Casual search: "They mean" plus the latest message

Status: completed
Blocked by: —

PRD: `.scratch/knowledge-steering/PRD.md`. Decision D6 in `GRILL.md`. Read `docs/message-pipeline/README.md` first.

## What to build

The Casual knowledge search stops using the User's last 8 texts.

- **Meaning search:** the Understanding's "They mean" line plus the latest message (with its Replied-to Text, as today).
- **Word search:** the latest message only (with its Replied-to Text).
- Building the search text is a pure function in core, so the stage planners can build theirs alongside it in issue 04.
- The Life Threads "texts to search" setting is no longer used for knowledge. Life Threads keep using it.
- Don't touch how entries are formatted for prompts (issue 01 does that).
- Update the Knowledge entry in `CONTEXT.md` and the Recall part of `docs/message-pipeline/README.md`.

The owner sets the closeness bar from 55 back to 60 in the Dashboard. No code change; just remind them in Comments.

## Acceptance criteria

- [x] Search text rules: meaning = "They mean" + latest message; words = latest message; "They mean" empty → latest message only (Seam 2)
- [x] After a long chat about friends, "the 'i' was just a typo 😁" shows no candidates to the Casual Planner (Seam 1, real Postgres and published knowledge)
- [x] "Hmm say more" with "They mean" about holding someone to a standard they don't meet → "Should" statements is a candidate (Seam 1)
- [x] Knowledge base Postgres tests cover searching with the new text
- [ ] Checked in the running app (`/run`): the two messages above, with the candidates shown in the Model Call Log; evidence in Comments — **checked, and failed with the real Understanding and embedder**: the typo turn still showed 3 items and "Hmm say more" didn't find "Should" statements (see Comments). The owner chose to ship it anyway; follow-up is issue 07.
- [x] `uv run ruff check .`, `uv run ruff format --check .`, `uv run mypy` and `uv run pytest` pass

## Out of scope

- The closeness bar value (owner, Dashboard)
- Stage planner searches (issues 04–06)

## Comments

### 10 Dec 2026 — built, but the running-app check doesn't match the plan (agent)

**Built** (commit 0b4394b5, branch `worktree-ks-issue-03`): `casual_search_text` in `core/knowledge_retrieval.py` (pure). Meaning search is "They mean" + the latest text (after its Replied-to Text). Word search is the latest text alone. `KnowledgeRetrieval.candidates` uses it. Life Threads still use `life_threads_texts_to_search`. Tests: 5 pure tests (`tests/test_knowledge_search_text.py`). 2 Seam 1 tests in `tests/test_knowledge_base.py` (the typo one fails on the old code and passes on the new). `CONTEXT.md` and the pipeline doc are updated. ruff, format and mypy pass.

**/run** (worktree stack, real models, real 50 published items copied from the main DB, Admin run Users, `CHAT_CHANNEL_ADAPTER=load_test`). The local bar is 55, the same as prod.

- Typo turn after 6 texts about friends. "They mean" was: *"They're waving off a small typo with a grin, stepping back from the heavy question about whether their friends are real…"*. The Casual Planner was shown Opening up a little at a time, Rejection sensitivity and Emotional suppression (66–67% close). **That fails the criterion.**
- "Hmm say more" after a girlfriend-lateness chat. "They mean" was: *"They're still in it, thinking rather than answering…"* (it doesn't name the topic). The planner was shown Mind-reading, Decentering and Intolerance of uncertainty. **"Should" statements was not offered, so that criterion fails too.** It was offered one turn earlier, on "tbh i'm late all the time too".
- Old search vs new on the same turns: about the same items, at both 55 and 60. Raising the bar to 60 changes nothing here: all of these score 64–69%.
- The real embedder (bge-small) barely tells items apart. "the 'i' was just a typo 😁" on its own scores 61.7% against "tyranny of the should". Even D6's own example ("They hold their girlfriend to a standard they don't meet themselves.\nHmm say more") puts Avoidant attachment first (63%), and "Should" statements isn't in the top 3.
- The fake embedder in the tests counts shared words, so the Seam 1 tests pass but don't show real-model behaviour.

**Open question for the owner:** the search text alone can't deliver D6's two examples. Ship this as is and handle retrieval quality in a follow-up? Or rethink first? Not merged, and the two running-app criteria are unticked.

**Owner decision (10 Dec 2026):** ship as built, and file a follow-up on retrieval quality: issue 07, `07-knowledge-search-tells-items-apart.md`.

**Owner reminder:** set the knowledge closeness bar (`knowledge_closeness_percent`) from 55 back to 60 in the Dashboard (Platform settings) in prod. No code change is needed. The /run above shows that 60 alone won't stop the typo turn's items (they score 64–69%), but it is still the agreed setting.

**Code review (10 Dec 2026):** Standards found no hard violations. Fixed: renamed `latest_message` → `latest_texts` and the `candidates` argument `meaning` → `means`; rewrapped the `candidates` docstring and noted that the Stage Planners use it for now; added `Args:` to the test helper. Spec fixed: the CONTEXT.md issue 01 note no longer says the search change isn't built; dropped a "Three kinds of friendship" check that proved nothing; added a direct Postgres test (`test_the_knowledge_base_searched_with_the_casual_text_finds_only_what_fits`). Known side effect, as the pipeline doc says: the Stage Planners and the Act Direct ask also search on the latest message until issues 04–06.

**Evidence per criterion (10 Dec 2026):**

- Search text rules: 5 pure tests in `tests/test_knowledge_search_text.py`, all passing.
- Typo after a friends chat: `test_after_a_long_chat_about_friends_a_typo_note_finds_no_knowledge`. It fails on the old code and passes on the new.
- "Hmm say more": `test_a_short_say_more_finds_what_they_mean` passes. It would also pass on the old code, so it only guards against going backwards.
- Postgres tests: `test_the_knowledge_base_searched_with_the_casual_text_finds_only_what_fits` (real Postgres, fake embedder).
- Running app: not met. See the /run note above.
- Checks after rebasing on main (f2e847ca): `uv run pytest` gave 3430 passed in 11:07. `ruff check`, `ruff format --check` and `mypy` all pass.

## Completion

- Completed: 2026-12-10
- Commit: 0fcd4b8d (merge into main; branch commits 8b11a0a3, 9665eebd, 5d2e2ce7)
