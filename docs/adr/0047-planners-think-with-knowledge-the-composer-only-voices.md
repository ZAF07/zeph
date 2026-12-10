# Planners think with Knowledge; the Composer only voices it

Status: accepted (the owner, 10 Dec 2026, `.scratch/knowledge-steering/GRILL.md`, D1 to D9). Sharpens ADR-0021 and ADR-0044. Built for Casual replies (knowledge-steering issue 01, 10 Dec 2026: the planner sees the full item and writes a point; the Composer gets only the point, the "never say" lines and claims asked about). Built for the Casual search (knowledge-steering issue 03, 10 Dec 2026: "They mean" plus the latest message by meaning, the latest message alone by words). Its running-app check showed the 8-text search was only part of the cause of off-topic items: the embedder puts almost every item 60–70% close to any emotional text, and "They mean" often restates the chat's topic, so the typo turn still brought up three items. The owner shipped it anyway, and retrieval quality is issue 07. Built for Reflect (knowledge-steering issue 04, 10 Dec 2026: the concepts linked to the Formulation's item plus at most 2 matched to the Journey quotes and the latest message, in full; the planner writes the point). Not built yet: the Understand and Act stage planners (issues 05 and 06).

In production from 6 to 10 Dec 2026, 75 Casual replies were shown knowledge entries and 1 used one. The entries were often off-topic ("the 'i' was just a typo" brought up Decentering), because the search ran over the User's last 8 texts. Every planner saw only an item's name and definition, never "When it fits", so it could not judge fit ("Should" statements was skipped for "adults should handle conflict maturely" because its definition's example is about exam marks). The full item went to the Response Composer as an optional extra, so the Composer, not the planner, decided whether and how to use it. We decided:

- **The planner is the brain; the Composer only voices it.** Each Planner (Casual and each stage) does all the thinking and decides what to say. The Response Composer turns that into Zeph's persona and voice without changing what the planner wants to say. Knowledge reaches the Composer only as the planner's point in the Reply Brief (e.g. "Ask whether 'friends should ask' feels like a rule to them, so it hurts more when it's broken. Don't call it a flaw."), plus the item's "never say" lines (limitations, `not_when`) as a safety net. When the User asks where an idea comes from, the planner passes the exact claim, its source and how sure it is.
- **Planners see the item, including "When it fits".** Each candidate is shown with its definition, `applicability`, mechanism and limitations. Tier gating of the Reflect and Act fields (ADR-0042) is unchanged.
- **Casual: a silent lens, named only when asked.** Knowledge mainly shapes the Read and the next question without naming the idea. Zeph names it only when the User asks, or the fit is strong and they aren't struggling. The Read comes first: knowledge sharpens it or waits for the next turn, never displaces it.
- **Casual search: "They mean" plus the latest message.** Meaning search on the Understanding's "They mean" line and the latest message; word search on the latest message only.
- **Journeys get knowledge from their anchor, then from the User's Journey quotes.** Understand: the Formulation's own item, plus mechanisms (never other constructs) matched to the User's quotes across the Journey; silent in Explore, offered as "could it be…?" from Share on. Reflect: the concepts linked to the item, plus up to 2 concepts matched to the Journey quotes. Act (provisional, no Act in prod yet): the linked practices, plus up to 2 matched to the Journey quotes and the change goal.
- **The gap list drives the knowledge pipeline.** A Pattern with no fitting item goes on a list that `find-items` reads; the owner picks what to build.

## Considered Options

- **Keep the full item in the Composer, add "When it fits" to the planner only.** Rejected: the Composer would still decide about knowledge, and the lens use happens in the planner's Read and question.
- **Name ideas openly in Casual chat when they fit.** Rejected: unasked, mid-vent, it reads as a lecture; the product's heart is noticing and asking.
- **Show other constructs during Understand.** Rejected: the Journey already has its "what you're like" answer; a second construct competes with the Formulation. Example: Avoidant attachment was shown beside Rejection sensitivity, close to its opposite.
- **Measure with evals.** Rejected for now: evals cost money; free read-only prod counts showed the problem.

## Consequences

- Planner prompts grow by about 800 words per item shown (~2,500 at 3 items). The Composer's prompt shrinks.
- The Reply Brief's Knowledge becomes the planner's point and the "never say" lines, not raw entries; the Composer's "Optional extras: Knowledge passages" goes.
- Stage planners need the Journey's recorded quotes as search text.
- Success is checked by read-only prod counts and reading 5 real turns (D9).
