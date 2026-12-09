# User Memory: what Zeph keeps and when it uses it

What Zeph keeps about a User, which step writes it, which step reads it, and how the User sees and deletes it. Terms in **bold** are defined in `CONTEXT.md`. For the full reply path, see `docs/message-pipeline/README.md`.

One home for each thing learned: **a fact is a Memory Item, a story is a Life Thread, and what keeps showing up across stories is a Pattern.**

## The kinds of User Memory

All of these are written when a Conversation ends (after the quiet gap, `conversation_quiet_gap_minutes`, 15 to start). Numbers are starting values of Platform Settings unless marked "in code".

| Kind | What it is (example) | Written by | Read by | Table | Code |
|---|---|---|---|---|---|
| **Memory Item** | One fact in one **Memory Category** ("Goes by Sam", a goal) | Step a, one model call. Also onboarding answers (`remember_onboarding`) | Every reply: items in "always include" categories, plus categories the Casual Planner picks by name | `memory_items` | `core/post_conversation.py` (`DayMemoryWriter`), `core/user_memory.py` |
| **Day Summary** | One per User per day: what was said, the mood arc, what Zeph offered and how it landed | Step a, rewritten from all of that day's messages | Newest 3 go into every reply; older ones found by meaning | `day_summaries` | `core/post_conversation.py`, `core/memory_retrieval.py` |
| **Shared Photo** | A photo that matters, with a description and why it matters ("Miso is their cat") | Step a, only while Photo Viewing works | All of them go into the reply when the Casual Planner picks the "Shared Photos" group | `shared_photos` | `core/photos.py` |
| **Life Thread** | An ongoing story ("job hunt", "falling-out with sister"), open or settled | Step b, one model call | Recall, before every reply (`ThreadReminder`) | `life_threads` | `core/life_threads.py` |
| **Life Map** | Per life area (work, family, ... ten, fixed in code): what Zeph knows (Known) and which checklist points are missing (Missing) | Step b2, one model call, only for the areas the Conversation touched (none without one) | The Memories page (Known only); the Life Map Curiosity (Missing) | `life_map_areas` (and `life_areas` for Admin-edited names) | `core/life_map.py` |
| **Observation** | Something meaningful the User said, with their exact words and one of 7 types | Step c, one model call; code checks each quote | The Pattern step | `observations` | `core/observations.py` |
| **Pattern** | Their own situation → response, built from at least 2 Observations | Step c2, one model call (none without new Observations); code sets the status | The Memories page; the Formulation step | `patterns`, `pattern_evidence` | `core/patterns.py` |
| **Formulation** | A hypothesis on why a Pattern happens, grounded in one published knowledge version | Step c3, one model call per Formulation (none without new Observations); code sets the status and limits | Nothing yet; Curiosities and the Read (intelligence-engine issue 06) | `formulations`, `formulation_evidence` | `core/formulations.py`, `core/formulation_rules.py` |
| **Move Outcome** | How one Move went, in which situation and mood ("suggested a walk; it helped") | Step e, one model call | Before every reply, by meaning (`MoveOutcomeFinder`) | `move_outcomes` | `core/move_outcomes.py` |
| **User Portrait** | A short picture of who they are, now | Step f, last, one model call | The Understanding and every reply ("Who they are") | `user_portraits` | `core/user_portrait.py` |

For Observations and Patterns (tagging, scoring, states, sharing), see `docs/pattern-pipeline/lifecycle.md` and `docs/pattern-pipeline/tagging.md`. Not repeated here.

**Memory Categories** are Admin-managed (admin page `memory-categories`, `core/memory_categories.py`). One can be archived, never deleted: its items stay for the User to see and delete, but get no new ones and no longer go into replies. A Required Memory Category (named by the onboarding and Home goals settings) can't be archived.

### Curiosities are not User Memory

**Curiosities** (things Zeph wants to ask later, guesses included) are internal (ADR 0017). Users don't see them. They are made at Conversation end (step d, table `curiosities`, `core/curiosities.py`), but they are not User Memory. Delete My Data removes them. Deleting the Memory Item or Life Thread one came from removes it too (cascading foreign keys `source_memory_item_id`, `source_life_thread_id`). So does deleting the kept quote, Pattern or Prediction it is about.

### Not User Memory either

- **Knowledge** is a shared knowledge base, never about one User.
- **Personal Stickers** are kept at every Conversation end while the Personal Stickers Feature works, but are separate.
- **Understandings** and **Casual Plans** are removed with the messages they were made for.

## Conversation-end order

`PostConversationProcessor.process` in `core/post_conversation.py`. Each step uses what the earlier ones wrote.

| # | Step | Runs when |
|---|---|---|
| 0 | Personal Stickers (not User Memory) | Personal Stickers works |
| a | Day Summary, Memory Item changes, Shared Photos (one call) | Always |
| b | Life Threads | Always |
| b2 | Life Map: Known and Missing for the life areas the Conversation touched (understand-reflect-act issue 03) | Always; the model call only when a Memory Item or Life Thread it changed is tagged with an area |
| c | Observations (intelligence-engine issue 03) | Always |
| c2 | Patterns: link Observations, set statuses (intelligence-engine issue 03) | Always; the model call only with new Observations |
| (old b2) | Tag Observations (removed 4 Dec 2026) | Also Pattern noticing works |
| b3, b4 | Settle reactions and Predictions, score Patterns, ready gate | Also Pattern noticing works |
| c | Unmatched Patterns | Always |
| c2 | Familiarity | **Always** |
| d | Curiosities, then Agenda, starter Thought Experiments, Prediction follow-ups | Also Curiosities works (each has its own extra gates) |
| e | Move Outcomes | Always |
| f | User Portrait | Always |

Why the order matters:

- Life Threads (b) return the Threads the Conversation touched. Tagging (b2) and Patterns (c) need them, so an Observation can link to its Thread.
- Scoring (b3) needs the Observations from b2. The ready gate needs the scores.
- The Life Map (b2) needs the area tags steps a and b saved, so it runs right after them.
- The Portrait (f) is written last, from everything above.

Failures: if step a's model call raises, the Conversation stays unprocessed and the next tick tries again. An unreadable answer is asked once more, then nothing is saved and it is marked processed. Every later step logs its own failure and is not tried again, so nothing is added twice.

## Recall: how memory is found for a reply

Plain code, no model call. Runs in `ReplyService` (`core/reply_service.py`): saved memory is read before the Understanding; Threads, Patterns, Curiosities and Move Outcomes are found between the Understanding and the Casual Planner; the memory section, with older Day Summaries, is written after the Casual Planner.

**Embeddings.** `FastEmbedEmbedder` (`adapters/fastembed/embedder.py`) runs `BAAI/bge-small-en-v1.5` locally, 384 numbers per text. Stored in pgvector columns in Postgres (`EMBEDDING_SIZE` in `adapters/postgres/tables.py`). Search is cosine closeness; a "percent" setting is the bar. Queries live in `adapters/postgres/repositories.py`. The knowledge base is read by `adapters/postgres/knowledge_base.py`.

What has an embedding: Day Summaries, Life Threads, Move Outcomes, unmatched Patterns. Memory Items don't: they are picked by category. If embedding fails, the item is still saved, just not found by meaning.

| What | How it is found | Settings (start) |
|---|---|---|
| User Portrait | Always | — |
| Memory Items | "Always include" categories, plus those the Casual Plan names | — |
| Newest Day Summaries | Always | `recent_conversation_summaries` (3) |
| Older Day Summaries | By meaning, on the Understanding's `look_up_past` phrases; the User's own only | `older_summaries_per_reply` (3), `older_summaries_closeness_percent` (68) |
| Life Threads | By a person or thing named, or by meaning, on what the User means plus latest texts. Open first. Stay in mind for the Conversation (`life_threads_in_mind`) | `life_threads_texts_to_search` (8), `life_threads_closeness_percent` (62), `life_threads_per_reply` (10) |
| Unmatched Patterns | Through a linked Thread in mind, or by meaning. Stay in mind (`patterns_in_mind`) | `pattern_closeness_percent` (52), at most 10 (`MOST_PATTERNS_IN_MIND`, in code) |
| Move Outcomes | By meaning, on the latest 3 texts (in code) | `move_outcomes_per_understanding` (3), `move_outcomes_closeness_percent` (65) |
| Due Curiosities | Waiting ones whose "not before" day has come (`CuriosityRaiser.due`) | see `curiosities.py` |
| Shared Photos | All of them, when the Casual Planner picks the group; Photo Viewing must work | — |

Patterns of Pattern Types reach the Casual Plan through `PatternSharing` (one ready to offer, ones already told, ones contested), not through Recall. See `docs/pattern-pipeline/lifecycle.md`.

The Casual Planner picks what the reply uses. `MemoryRetrieval.recall` (`core/memory_retrieval.py`) then writes the memory section for the reply.

**Knowledge is not User Memory.** `KnowledgeRetrieval` (`core/knowledge_retrieval.py`) searches published knowledge versions with Recall's texts, by meaning (`knowledge_closeness_percent`, 60) and by at least two shared words, merges the two lists and shows the Casual Plan the best `knowledge_entries_per_reply` (3); the entries it picks go to the reply in full (ADR-0039).

**Past days word for word.** The Casual Planner can call the `past_day` tool (`core/past_day.py`) to read one day's raw messages. It finds none past `message_retention_days`, and then answers from the Day Summary.

## User Memory is always on

User Memory can't be turned off, by a User or an Admin (ADR-0040, intelligence-engine issue 05). There is no switch, no chat tool and no Feature for it, and no step checks for it.

- Every Conversation-end step above runs for every User. Onboarding answers are always saved as Memory Items (`remember_onboarding`).
- Users are told at Onboarding (the AI Notice and the Memory step) that Zeph remembers what they share.
- Asked in chat to stop remembering, Zeph says it can't and says how to delete: forget one thing in chat, delete any memory on the Memories page, or Delete My Data. The words come from `reply_settings_instructions` (and `reply_delete_data_instructions` when Settings in Chat is off).
- Users stay in control by deleting: single memories, Delete My Data, Account Deletion.

## The Memories page

`web/src/app/(dashboard)/(user)/memories/page.tsx`, built from `web/src/components/Memories.tsx`. Tabs are in `memoriesTabs` (`web/src/lib/memories.ts`); `?tab=` picks one. Labels are Copy slots `memories.tabs.<tab>`, starting words below.

| Tab (`?tab=`) | Shows | API (`adapters/http/dashboard_api.py`) |
|---|---|---|
| Life map (none) | The User Portrait (delete only), then what Zeph knows (Known) in each life area, each deletable; areas with nothing known are named in one line | `GET`, `DELETE /api/user-portrait`; `GET /api/life-map`, `DELETE /api/life-map/{area}` |
| Patterns (`patterns`) | The User's Patterns | `GET /api/patterns`, `DELETE /api/patterns/{id}` |
| What's going on (`threads`) | Life Threads, open first. Delete only | `GET /api/life-threads`, `DELETE /api/life-threads/{id}` |
| Facts (`facts`) | Memory Items by category, archived ones too. Delete one or all | `GET`, `DELETE /api/memory-items`, `DELETE /api/memory-items/{id}` |
| Conversation Summaries (`summaries`) | Day Summaries | `GET /api/day-summaries`, `DELETE /api/day-summaries/{id}` |
| Photos (`photos`) | Shared Photos. The image is fetched from Telegram by `file_id`, never stored by us | `GET /api/shared-photos`, `GET .../{id}/image`, `DELETE .../{id}` |
| Things you said (`quotes`) | Kept quotes (Observations), no Pattern named | `GET /api/kept-quotes`, `DELETE /api/kept-quotes/{id}` |

In chat, the User can also forget one Memory Item or Life Thread (`list_memories`, `forget_memory` in `core/chat_settings.py`).

What a delete does (`UserMemoryService` in `core/user_memory.py`, `PhotoService.delete_shared` in `core/photos.py`):

- Deleting a Memory Item, Day Summary, Life Thread, Pattern or Move Outcome asks for a Portrait rewrite (`request_rewrite`). The scheduler tick (every 60 seconds, `SCHEDULER_INTERVAL_SECONDS` in `main.py`) runs `PortraitWriter.rewrite_requested`. If the rewrite fails or comes back empty, the Portrait is cleared instead.
- Deleting a Memory Item or Life Thread also deletes the Life Map summary of each life area it is tagged with (the summary may repeat it); the area is written again the next time a Conversation touches it. Deleting all Memory Items deletes the whole Life Map.
- "What helps you" (Move Outcomes) left the page on 6 Dec 2026 (understand-reflect-act issue 03); Move Outcomes are still kept and used for replies, and `GET`, `DELETE /api/move-outcomes` remain.
- Deleting a Life Thread also removes its Observations and its evidence in Patterns, then scores Patterns again.
- Deleting a Pattern or a kept quote scores Patterns again. A record of each deleted quote is kept, without its words (`deleted_quotes`). Details in `docs/pattern-pipeline/lifecycle.md`.
- Deleting the Portrait clears it until a later Conversation end with User Memory working.

## How long it is kept

- **Until the User deletes it.** Nothing in User Memory has an end date.
- **Message Retention doesn't touch it.** `MessageRetention.delete_expired` (`core/message_retention.py`) deletes only messages and Model Call Log entries older than `message_retention_days` (30). Conversations stay, so Observations keep their quotes (ADR 0027).
- **Delete My Data removes all of it**, plus Curiosities, Explorations and hidden Patterns, and makes Familiarity new again (`delete_user_data` in `core/user_data.py`). The account stays. Account Deletion removes the same, plus the account.

## Where to look when changing each part

| To change | Look at |
|---|---|
| Order of Conversation-end steps | `PostConversationProcessor.process`, `core/post_conversation.py` |
| Day Summary, Memory Items, Shared Photos | `DayMemoryWriter`, `core/post_conversation.py`; prompt `memory_processing_prompt` |
| Life Threads | `LifeThreadKeeper`, `ThreadReminder`, `core/life_threads.py`; prompt `life_thread_keeping_prompt` |
| Observations and Patterns | `docs/pattern-pipeline/lifecycle.md` (table at the end) |
| Unmatched Patterns | `PatternKeeper`, `PatternReminder`, `core/patterns.py` |
| Move Outcomes | `MoveOutcomeKeeper`, `MoveOutcomeFinder`, `core/move_outcomes.py` |
| User Portrait | `PortraitWriter`, `core/user_portrait.py`; prompt `portrait_prompt` |
| Curiosities | `CuriosityKeeper`, `CuriosityRaiser`, `core/curiosities.py` |
| Memory section of the reply | `MemoryRetrieval`, `core/memory_retrieval.py` |
| Memory Categories | `MemoryCategoryService`, `core/memory_categories.py` |
| See and delete | `UserMemoryService`, `core/user_memory.py`; routes in `adapters/http/dashboard_api.py` |
| Embeddings and search | `adapters/fastembed/embedder.py`; vector queries in `adapters/postgres/repositories.py` |
| Retention and Delete My Data | `core/message_retention.py`, `core/user_data.py` |
| Settings' starting values | `src/companion/seed/platform_settings.yaml` |

A migration that reloads a seed prompt uses `reload_prompt_unless_edited`. See `src/companion/adapters/postgres/migrations/README.md`.
