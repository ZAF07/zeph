# Zeph leads Journeys

Status: accepted (10 Dec 2026, `.scratch/zeph-leads-journeys/GRILL.md`, Q1 to Q10). Changes ADR-0044 ("the Director holds the Direction unless the Understanding gives a reason to change"). Built 10 Dec 2026 (zeph-leads-journeys issues 01 to 06, `.scratch/zeph-leads-journeys/`).

Under ADR-0044 the Director moved to a Journey only when the User gave it a reason. The User doesn't know Zeph is looking at their patterns, so they almost never did. On 10 Dec 2026 the owner had 5 unstarted Understand Journeys, and the Director picked Casual on all 28 replies, even though the chat had several calm moments. The owner's principle: this is self-development, so Zeph should lead firmly when the moment comes. Casual chat still matters, because it is how Zeph gets to know the person. We decided:

- **Code picks a Due Journey, and the Director judges the Opening.** Before each Director call, code marks at most one Journey as the **Due Journey**, in this order: carrying on a started, active Journey; then a Reflect or Act Journey waiting for its invitation; then the unstarted Understand Journey with the most supporting Observations, oldest on a tie. An agreed Follow-up time still wins over everything. The Director only decides whether the latest message is an **Opening** (a lull, a topic winding down, a short "haha yeah", a hello, the start of a Conversation; never mid-story, upset, busy or leaving). At an Opening, a Due Journey is a reason to change. Code still forces Casual while the User is struggling or the Safeguard was set off. Once a Journey has been due for 2 Conversations without being taken it is **overdue**, and the Director takes it at the first calm message. A commitment follow-up whose "ask by" day is today goes first.
- **Understand starts with no invitation.** Explore is quiet: Zeph asks about their life where it touches the pattern and never says why (ADR-0045). Asking first would give the reason away before Share.
- **Invitations leave Curiosities.** The Reflect and Act invitations are no longer Journey invitation Curiosities that the Casual Planner asks. The Director picks the Journey's stage at an Opening, and its Stage Planner opens with the invitation. Only Journey rules hold it back: never while struggling, the weekly cap and the rests. A Due Journey wins an Opening over every Curiosity except that commitment follow-up.
- **Rests instead of waits.** Nothing waits for the User to raise it. Two brush-offs rest a Journey for an Admin-set time (3 days to start), a first "no" for an Admin-set time (7 days to start, down from 30), and "not now" until the next day. After a rest it can be due again. A second clear "no" ends it.
- **The share limits are removed.** No gap between shares, no wait for a reaction and no limit on how many Formulations are Exploring. The Journeys active at once (started Understand Journeys now count, resting ones don't) is the only natural limit left.
- **The weekly cap counts only starts:** an Understand Explore started, or a Reflect or Act invitation raised. Carrying on a started Journey doesn't count; its pace comes from Openings, the rests and Drift.
- **One Journey per Conversation.** Once a Journey reaches a natural stop (a step reached, or "another time" after Drift), no Journey is due for the rest of the Conversation, and the chat stays Casual.
- **The Journey nudge is retired.** Zeph no longer asks "want to start or carry on one of your Journeys?". The Casual Planner never sees Journeys, and the `journey_nudges` table is dropped.

## Considered Options

- **Prompt only: tell the Director to "start one at a calm moment".** Rejected: the Director already picked Casual 28 times out of 28. A model asked to choose can keep putting it off. Splitting the job lets the model delay a start but not skip it forever.
- **Keep the Journey nudge** (the Casual Planner asks whether they want to explore their Journeys, then lists them). Rejected: it asks the User to lead, which is the passivity we are fixing, and listing Journeys by name gives away Explore. Zeph leads instead of asking.
- **Keep a gap between Formulation shares** (7 days). Rejected by the owner: it makes Zeph too passive. Example: Explore A on Monday, B on Wednesday, share A on Friday; B is ready on Saturday but would wait until the next Friday.

## Consequences

- Zeph raises Journeys far more often. The weekly cap (starts only), the active-at-once limit, the rests and Drift are what keep the pace humane, so Admins tune those settings rather than prompts.
- Curiosities get fewer Openings while a Journey is due. Life Map questions come when no Journey is due, or while the due one rests.
- The Director prompt carries the Opening judgement. Its Eval set needs Opening and not-an-Opening cases (mid-story, upset, leaving).
- A Check-in can carry the Due Journey's first question or invitation (issue 05), so a User who never writes first still gets led. It is a fixed-behaviour Check-in Kind, offered only when code finds a Due Journey (the same rules the Director uses) and the User isn't struggling, never for a Check in Now, and its reply opens the Conversation on that Journey as a Follow-up's reply does.
- The weekly cap counts a start wherever it happens: an Explore or invitation in chat, or a Due Journey Check-in once it is sent, answered or not. Because it counts only starts, a started Journey is always listed and can always be carried on, even past the cap (issue 05 fixed a listing that still hid them).
