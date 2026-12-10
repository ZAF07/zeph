# Grill: Zeph starts Journeys itself

Started 10 Dec 2026. Questions and answers in the order asked.

## Problem

In prod (10 Dec 2026) the owner had 5 Understand Journeys, every step pending since 9 Dec. Today the Director picked Casual on all 28 replies ("no Journey moment or ask for help"). Nothing let Zeph start one on its own:

- ADR-0044 says the Director holds the Direction unless the Understanding gives a reason to change. A Journey the User never raised is never a reason.
- The Journey nudge only covers Journeys that are already started or invited (`journey_nudge_rules.may_nudge`).
- Understand Journeys have no invitation. The Share and Explore Curiosities were retired on 8 to 9 Dec.

**Owner's goal:** Zeph starts unstarted Journeys of every stage and leads where it can. It never waits for the User, because the User doesn't know their Formulations exist, so waiting means gambling that they land on the topic.

## Q1. How does an Understand Journey start?

**Question:** Explore is meant to be quiet: Zeph asks about the User's life where it touches the pattern and never says the reason (ADR-0045). Asking first ("want to look at why you say yes to everyone?") would give the reason away before Share. Should Understand have an invitation?

**Recommended:** no invitation for Understand. The Director may switch from Casual to an unstarted Understand Journey's Explore at a calm moment without being asked. Reflect and Act keep their stage invitations, because by then the User has recognised the pattern.

**Answer (owner):** agreed. Zeph starts Explore when the moment allows in a Casual Conversation. It doesn't wait for the User to start it.

## Q2. Who decides it's time to start Explore: code or the model?

**Question:** the Director picked Casual 28 times out of 28. If we only tell it "start one at a calm moment", it may still pick mostly Casual.

**Recommended:** split the job.

- **Code** marks one Journey as **due to start**. It's shown to the Director as "Zeph should start this at the next opening".
- **The Director** only judges whether this message is an opening (not mid-story, upset, busy or leaving). Code already forces Casual while they're struggling.

The model can delay a start but can't skip it forever.

**Answer (owner):** agreed.

## Q3. How many Journeys are due to start at once, and which goes first?

**Question:** the weekly cap is 3 Journey asks Zeph makes on its own, across all stages. The 2 active-at-once limit leaves out Understand Journeys. The owner has 5 Understand Journeys waiting.

**Recommended:**

- **One due to start at a time per User**, across all stages.
- **Order:** a Reflect or Act invitation already waiting goes first, because the User has recognised that pattern. Then the Understand Journey with the most supporting Observations, oldest first on a tie.
- **Starting one counts as 1 of the 3 weekly asks.** After it starts, its later steps are handled as they are now.

**Answer (owner):** agreed.

## Q4. What if Zeph never finds an opening? Can a Check-in start a Journey?

**Question:** first asked as "what if the Director never sees an opening?". The owner pointed out that today's chat (10 Dec) had many: "So what's good?" (02:46), "Good times" (02:55), and "Yeah exactly haha / I'll figure it out" (03:23), which Zeph used for a Life Map question about the van instead. The sister story was also rich Explore ground for "when someone they count on seems to pull back". So the problem was that the Director was never told to use the openings, not that there were none. The owner also asked about the "Journey check-in". That is the Journey Follow-up, which is only sent at a time the User agreed for a step already under way, so it can't start an unstarted Journey. Stage invitations are never sent in a Check-in today.

**Recommended:**

- **The start of a Conversation is an opening** (a hello, or a reply to a Check-in), unless the first message is mid-story, upset or busy.
- **Overdue:** once a Journey has been due to start for 2 Conversations without starting, the Director is told to start it at the first calm message. A topic winding down is enough.
- **A Check-in may start the Journey that's due, at any stage.** Understand: the Check-in opens with an Explore-style question about their life, never the reason. Their reply starts the Conversation on that Journey, like a Follow-up reply (the Director holds it). Reflect and Act: the Check-in carries the stage invitation. It counts toward the Check-in limits and the 3 weekly asks. Never while they're struggling, and never when Check-ins are off.

**Answer (owner):** agreed.

## Q5. What happens when the User dodges it or says no?

**Question:** today 2 brush-offs pause a Journey "until the User raises it" (`journey_rules.is_held_by_brush_offs`). The nudge can come back to it after `journey_nudge_wait_days` (3 in prod), but only for one already started or invited. A first "no" pauses it for `journey_pause_after_no_days` (30 in prod), then Zeph asks once more, and a second "no" ends it. "Not now" is asked again from tomorrow.

**Recommended:** 2 brush-offs rest the Journey for `journey_nudge_wait_days` (3), then it can be due again. It never waits for the User to raise it. While it rests, the next Journey in the order is due. "No" and "not now" stay as they are. A clear "I don't want to talk about X" during Explore counts as a "no" for that Journey.

**Answer (owner):** agreed, with one change: a first "no" rests the Journey for **7 days** (down from 30), then Zeph raises it again itself through the normal start path. A second clear "no" ends it for good.

**Settled:**

- First "no": rest 7 days (new default for the Admin setting `journey_pause_after_no_days`), then due again.
- Second clear "no": ends it. Only the fact that it was declined is kept.
- 2 brush-offs: rest 3 days (`journey_nudge_wait_days`), then due again.
- "Not now": due again from tomorrow.
- While one rests, the next in the order is due.

## Q6. Once one Journey has started, when does the next become due?

**Question:** with one due to start at a time, a new one becomes due each time one starts. With 5 waiting and 3 asks a week, all 5 could be started within two weeks. Today the 2-active-at-once limit leaves out Understand Journeys.

**Recommended:**

- Started Understand Journeys count toward the 2-active-at-once limit (all stages). No new Journey is due while 2 are started and active.
- A resting Journey (after a "no" or brush-offs) doesn't count, so one the User avoids doesn't block the others.
- Share keeps its 7-day gap between Formulations.

**Owner asked for an example of the Share gap.** Explore A on Mon, Explore B on Wed, share A on Fri. B is ready Sat but waits until the next Fri, because A was shared less than 7 days ago.

**Answer (owner):** agreed on the first two points. **Rejected the Share gap:** it makes Zeph too passive, so there's no limit on how many shares happen.

**Settled:**

- Started Understand Journeys count toward the 2-active limit. Resting ones don't.
- All three share limits are removed: `formulation_share_gap_days` (7), `formulation_next_share_days` (14) and `formulations_exploring_at_once` (1). Share is ready when the Formulation is: 2+ supporting Observations, no contradicting one newer than the newest supporting one, and its knowledge version still published. The 2-active limit is the only natural limit left.

## Q7. At an opening, what wins: starting a Journey or a Curiosity?

**Question:** on 10 Dec at 03:23 ("I'll figure it out") the Casual Planner used the opening for a Life Map question about the van. Journeys and Curiosities compete for the same calm moments.

**Recommended:**

- A due Journey wins the opening. The Director switches to its stage, so the Casual Planner doesn't run and no Curiosity is asked in that reply.
- Curiosities get the openings when no Journey is due, or while the due one rests.
- The one exception is a commitment follow-up whose "ask by" day is today. It goes first, and the Journey starts at the next opening.

**Answer (owner):** agreed.

## Q8. Who asks the Reflect and Act invitation?

**Question:** today the stage invitation is a Journey invitation Curiosity, asked by the Casual Planner. Curiosity rules hold it back: spacing, the per-Need treatment ("only if it fits", "never") and the brush-off back-off. After Q7, a due Journey skips the Casual Planner altogether.

**Recommended:** the Director is the one starter for every stage. When a Reflect or Act Journey is due and the message is an opening, the Director picks that stage and its Stage Planner opens with the invitation. The answer (now, a time, not now, no) is judged as today. The invitation stops being a Curiosity, so only the Journey rules apply: never while struggling, the 3 weekly asks, the rests from Q5, and a Check-in may carry it (Q4).

**Answer (owner):** agreed.

## Q9. What about carrying on a Journey that has already started?

**Question:** today the Director only goes back to a started Journey when the User raises it, an agreed Follow-up time comes, or they say yes to a Journey nudge. A Journey at Validate or halfway through Reflect sits idle, just like an unstarted one.

**Recommended:**

- "Due" covers carrying on too. A started, active Journey whose next step is waiting can be due. Still one due at a time, and carrying on comes before starting a new one.
- At an opening the Stage Planner picks it up. Understand does it quietly. Reflect and Act briefly re-anchor ("last time we were looking at… shall we carry on?").
- The Journey nudge is retired. Zeph leads instead of asking.
- An agreed Follow-up time still wins over everything.

**Answer (owner):** agreed. The owner's principle: Zeph starts things more and leads. This is self-development, so Zeph should be firm and lead when the moment comes. Casual Conversations still matter, because they are how Zeph gets to know the person.

## Correction: prod settings

Prod has `journeys_active_at_once` = 5 and `journey_asks_per_week` = 5, not the seed defaults of 2 and 3. Q3 and Q6 apply with whatever Admins set.

## Q10. What should the weekly ask cap count?

**Question:** today every step Zeph raises on its own counts toward the weekly cap, once per Journey per Conversation. With Q9, carrying on raises steps all the time, so a cap of 5 would run out midweek and Zeph would go passive again.

**Recommended:**

- The cap counts only starts: a new Understand Explore, or a Reflect or Act invitation.
- Carrying on a started Journey doesn't count. Its pace comes from Openings, the rests (Q5) and Drift.
- At most one Journey per Conversation, started or carried on. Once it reaches a natural stop (a step reached, or the User drifts away), the rest of the chat stays Casual.

**Example given:** Mon, B is carried on at a hello (cap 0/5), Meaning is reached, then the chat goes Casual. Wed, A starts at an Opening (cap 1/5); the User drifts and says "another time", then Casual. Thu, A is carried on (cap still 1/5). Fri, B's agreed Follow-up is sent.

**Answer (owner):** agreed. The owner clarified that an **Opening** isn't only the User talking about something tied to a Journey. It is any calm moment: a lull, a conversation wrapping up, a simple "haha yeah", and so on. Added to `CONTEXT.md` as **Opening**, with **Due Journey**.
