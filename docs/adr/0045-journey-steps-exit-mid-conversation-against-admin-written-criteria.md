# Journey steps exit mid-Conversation, judged against Admin-written criteria

Status: accepted (8 Dec 2026, `.scratch/conversation-director/GRILL.md`). Changes ADR-0043 ("judged at Conversation end") and ADR-0042 (Understand had no steps). Built 9 Dec 2026 (conversation-director issues 01 to 12, `.scratch/conversation-director/`). Changed by ADR-0050 (11 Dec 2026, knowledge-led-replies issue 04): the Conversation-end final sweep now applies its verdict on any open Understand step too, Validate included, under the same rules, from the whole Conversation, Casual turns included.

If a step could only be judged at Conversation end, Zeph would keep validating after the User had already got there, and the Journey would feel endless. Understand also had no steps, so recognition came down to a "yes, that's me" plus 3 Observations. We decided:

- **Understand is a real stage** with the steps Explore → Share → Validate → Recognise, made with each Formulation. Share asks permission and works as the invitation. A "revised" Validate goes back to Explore, either with the same Formulation rewritten or, when other knowledge fits, a new one (the old one is Set aside as revised, so it can reopen).
- **Recognition needs all three Recognition points** (understands it, recognises it in their own experiences, connects it to specific behaviours, thoughts or emotions), each shown in the User's own words, plus 3 or more supporting Observations. Agreeing alone counts for none of them.
- **Any step can exit mid-Conversation.** The Stage Planner flags it, a separate **Step Check** call judges it after the reply is sent (before the next message, using the per-User queue from ADR-0032), and code applies the result. The Planner never marks its own work. Conversation-end Journey judging stays as a final sweep.
- **Every step's Exit criteria are written by a person and edited by Admins.** The model judges against them and never against its own idea. Code keeps only the hard rules: quotes must appear word for word in the User's messages, and the Observation floor.
- **Evidence is kept with its context:** the quote, the exchange around it (Admin-set, 6 messages to start) and a one-line note, saved as a copy so it outlives Message Retention (as in ADR-0027).
- When a Formulation is recognised, it shows on the Dashboard and Zeph sums it up in chat at the next reply.

## Considered Options

- **The Planner sets the step itself.** Rejected: a planner that marks its own work is biased toward "done".
- **Judge only at Conversation end.** Rejected: see above.
- **Hard-code the Exit criteria.** Rejected: the owner wants them in plain words, written by a person and tunable without a release.
