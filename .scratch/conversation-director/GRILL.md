# Grill: Conversation Director and stage planners

Started 8 Dec 2026. Every question and answer from the `/grill-with-docs` session, in order. The PRD for this feature will live next to this file.

## Starting point (agreed before the grill)

- Today one Reply Plan call is given everything (Journeys, Curiosities, Learning Aims, Conversation history) and decides everything. On Sunday 6 Dec from 5pm it looked like Zeph was on a Journey, but the model call logs show it was asking its own questions, not doing the stage's steps.
- New flow: Message → Understanding → **Conversation Director** → one planner → Response Composer → send.
- The Director picks the direction for this turn: **casual** or a **Journey stage** (Understand, Reflect, Act). It stays with the current direction unless the Understanding gives it a reason to change.
- Each direction has its own planner, with its own prompt, rules and state: **Casual Planner**, **Understand Stage Planner**, **Reflect Stage Planner**, **Act Stage Planner**. The Response Composer is still where every reply is written.
- Every planner gets the shared base: User Portrait, Life Threads and Life Areas, and which Journeys are active and at which step.
- The Casual Planner also gets Curiosities, Learning Aims and open threads. It sees Journeys only at a high level ("they're in Reflect"), so it can ask "how are the reflections going?", but never a stage's details (what's missing, step goals).
- Stage planners get their stage's full state (step, what's known, what's missing). They don't get Curiosities or Learning Aims.
- What the User says in casual chat is processed in the background and matched against the gaps in any Journey stage. When it fills a gap, the next Understanding notes it, and the Director can switch to that stage's planner, which carries on from there (e.g. "hm, interesting. want to talk a bit more about that?").
- Naming: **Understanding** stays the per-message reading step. **Understand Stage Planner** is the planner. "Understand" and "Understanding" are kept apart.
- Drifting off topic during a Journey: Zeph is firm and brings the User back a few times. If they still want to drift, it goes back to casual. Each stage's outcome is still processed afterwards (what's known now, what's still missing).

## Q1. Should Understand become a real Journey stage with fixed steps?

**Found in code:** Reflect and Act have fixed steps (`core/journey_rules.py` `STEPS_BY_STAGE`). Understand has only "Start understanding", used only for an Act Tier Direct ask. The real Understand work is done by loose Share and Explore Formulation Curiosities that the Reply Plan weighs against everything else. That gap is why Sunday's Conversation drifted.

**Recommended:** yes, one Journey per Formulation, with steps Explore → Share → Recognise.

**Answer:** Yes. The Understand stage was always meant to be part of the Journey. The steps are:

| Step | What Zeph does | Exit condition |
|---|---|---|
| **Explore** | Hypothesises a Formulation from Observations and Patterns. Gathers supporting and contradicting evidence. | Enough evidence to share a plausible hypothesis. |
| **Share** | Presents the Formulation as a possible explanation, not a fact. | The User has received the Formulation. |
| **Validate** | Works with the User to check whether the Formulation explains their experiences. | The Formulation is recognised, revised or rejected. |
| **Recognise** | Builds a shared understanding of the Formulation and how it shows up in the User's life. | Status becomes Supported and relevant. Goes on to Reflect only if the User's Tier is Reflect or Act. |

- If Validate ends in **revised**, the loop starts again at Explore with the revised Formulation.
- **Recognition** means the User:
  1. understands the Formulation,
  2. recognises it in their own experiences,
  3. can connect it to specific behaviours, thoughts or emotions.
- Zeph asks the User questions to draw out all three before a Formulation counts as recognised.
- Agreeing with Zeph plus 3 supporting Observations is **not** enough. The User must truly understand it.

### Q1 clarifications

**Mapping to today's statuses:** Explore = Hypothesised (exit is code's existing "ready to share" rule). Share = Exploring once sent. Validate = Exploring. Recognise = Exploring → Supported and relevant. Rejected → Set aside, Journey ends.

**Q1a. What exactly makes a Formulation recognised?**

Recommended: the judging call checks the three points. Each counts only with a quote in the User's own words, copied word for word from their messages (same rule as Reflect outcomes, D28). A bare "yes, that's me" counts for none. Points can be met across Conversations, and code tracks which ones are met. Supported and relevant = all 3 points met AND 3 or more supporting Observations.

**Answer:** Agreed, with two additions:
- Validate can't exit only at Conversation end, or Zeph gets stuck exploring and validating after the User has already got there, and the User feels it's going on with no end goal. Steps must be able to exit **mid-Conversation**, with the planner deciding when to call for a judgement, using the step's state.
- When a Formulation is recognised, it goes to the User's Dashboard (Home already has a recognised section, `HomeRecognised.tsx`), **and** Zeph explains it in chat, so the User doesn't need to open the Dashboard to see their understandings.

**Q1b. How does a step exit mid-Conversation?**

Recommended: this applies to every step in every stage. The planner flags "check step exit" but never sets the status itself. The flag triggers a small Step Check model call (same rules as Journey judging), which runs right after the reply is sent and before the next message is handled (the per-User queue, ADR-0032). Code applies the result. The next planner starts at the new step (e.g. Recognise opens with the summary). Conversation-end judging stays as a final sweep. This changes ADR-0043 and the Journey Step definition, so it needs a new ADR.

**Answer:** Agreed. Worked example the owner confirmed:

> Validate step, Formulation "they may say yes to everyone because someone's displeasure feels harder to bear than the cost of saying yes".
> User: "ok yeah that does sound like me. like last week when my manager asked me to cover the weekend, I said yes before he even finished, and I'd already promised my sister" … "honestly just that he'd be annoyed with me, and I couldn't stand that feeling. so I'd rather lose my weekend".
> The planner sees all 3 points in the User's own words and flags "check step exit". After the reply is sent, the Step Check confirms them with quotes and checks for 3+ supporting Observations. Code sets Supported and relevant, marks Validate and Recognise reached, and adds it to the Dashboard. The next reply, in the same Conversation, sums it up in chat, says it's on the Dashboard, and (Reflect Tier) offers to start Reflect.

**Added by the owner:** what counts as "understands", "recognises" and "can connect" is defined in a **human-written, Admin-editable prompt**. The model judges against it. The criteria are never hard-coded and never left to the model's own idea.

**Q1c. Do the Admin-written exit criteria cover every step, or only recognition?**

Recommended: every step in every stage (Explore, Share, Validate, Recognise, the Reflect steps and the Act steps) gets its own Admin-editable exit criteria, written by a human and seeded by a migration (`reload_prompt_unless_edited`). The Step Check is given the current step's criteria. Code keeps only the hard rules: quotes must appear word for word in the User's messages, and Supported and relevant needs 3+ supporting Observations.

**Answer:** Agreed: every step in every stage. Claude writes a solid first version of each step's criteria, and the owner edits them on the Dashboard if needed.

**Q1d. What happens when Validate ends in "revised"?**

Recommended:
- The Step Check returns "revised" with what the User said doesn't fit, in their own words.
- **Same knowledge still fits** (the why is close, but the details are wrong): the same Formulation is rewritten by the Formulation call (mid-Conversation, right after the Step Check) using that note. Its Journey goes back to Explore and its evidence is reassessed.
- **Different knowledge is needed:** the Formulation call writes a new Formulation with a new Understand Journey starting at Explore. The old one is Set aside as "revised", not "rejected", so it can still reopen.
- A revised Formulation still has to pass "ready to share" before it's shared again, so Zeph never shares on thin evidence. The 7-day gap between shares is waived for it, because the User is already engaged with it.

**Answer:** Agreed.

## Q2. What is the Director, what does it see, and what does it decide?

Recommended:
- **A model call** (its own Admin-editable prompt, model and Model Call Log step), because "is this the moment to start or carry on a Journey?" needs judgement that code can't make.
- **It sees:** the Understanding (including struggling and any "gap filled" note), the current direction and how many turns it's been held, the drift count, and a short list of Journeys (stage, step, status, ready to share or invited, paused or not). It never sees step details, Curiosities or Learning Aims.
- **It decides:** one direction (Casual, or a stage plus which Journey), with a one-line reason.
- **Code guards around it** (the model can't break these):
  - Struggling or Safeguard → Casual (listen). No Journey work while the User is struggling (as today).
  - A stage above the User's Tier, a paused or declined Journey, or one over the weekly cap is never offered as an option.
  - When the model fails, code keeps the current direction (or Casual if there is none).

**Answer:** Agreed.

## Q3. How exactly does drifting work during a Journey?

Recommended:
- **A drift** is the User moving to another topic while the direction is a stage. The Director judges it and code counts it per Journey stage in the Conversation.
- **The pull-back is done by the stage planner**, since it knows the step. It's firm but warm: it acknowledges what they said in a line, then brings them back ("hold that thought, I want to finish this first: what went through your head right before you said yes?").
- **Limit:** Admin-set, 2 pull-backs to start. On the next drift the Director switches to Casual. The step stays in progress with what was learned so far, and the outcome is processed (what's known now, what's still missing).
- **A drift-out counts as one brush-off** on that step. So the existing rule ("two brush-offs pause the step until the User raises it") still applies, and Zeph won't drag them back to the same step forever.
- **Not a drift:** the User is struggling, something urgent came up, or they say they want to stop. These go to Casual at once, with no pull-back. A clear "no, I don't want to do this" uses the existing "no" rules.

**Answer:** Agreed, with one addition: the **Casual Planner can nudge the User to start or carry on a Journey**, so a paused Journey never sits unnoticed. Owner's example:

> Zeph: "Haha that was great. So you have a couple of journeys going right now. Do you want to explore those now?"
> User: "oh yeah sure!"
> Zeph: "okay you have X, Y and Z. Which of these would you like to explore now?"

**Q3a. Rules for the Casual Planner's Journey nudge**

Recommended:
- **What it can nudge:** started Journeys that are active or paused by brush-offs (from an Admin-set wait after the pause, 3 days to start), and waiting invitations. Never a Journey paused by a first "no" (that keeps its own "ask once more after the pause" rule), and never a declined one.
- **When:** only at an opening (not mid-topic, never while struggling), at most once per Conversation, and it counts toward the weekly cap on Journey asks Zeph starts itself.
- **How Journeys are named:** each one gets a short, plain name in the User's terms (e.g. "saying yes to everyone"), written with the Formulation, so "X, Y and Z" reads naturally and never sounds clinical.
- **What happens next:** the User picks one (or says "whatever you think") → the next Director turn switches to that stage and Journey. A pick of a paused Journey un-pauses it. A "not now" is a soft no: it isn't a brush-off and isn't counted.
- **This changes** the CONTEXT rule "two brush-offs pause it until the User brings the topic up".

**Answer:** Agreed.

## Q4. How are Journey gaps filled from casual chat?

Recommended:
- **What a gap is:** for Understand, a Formulation's missing evidence (and its exploration questions). For Reflect and Act, the current step's goal and what's still missing for it.
- **When it runs:** a **Gap Match** step runs in the background after each reply that isn't on that Journey, before the next message is handled (same slot as the Step Check, per-User queue).
- **Cost guard in code:** it only calls the model when the User has open gaps **and** their latest messages are close in meaning to one (an Admin-set closeness bar). Most casual messages make no call.
- **What it writes:** a **Gap note**: which gap, and the User's words, quoted word for word. It doesn't move a step or change a status itself.
- **Where it goes:**
  - The next Understanding gets "gaps filled since last message", and the Director can switch to that stage. The stage planner carries on from the note ("hm, interesting, want to talk a bit more about that?").
  - At Conversation end the Observation and Formulation steps and Journey judging take the Gap notes in as evidence, as usual.

**Answer:** Agreed, with one addition: a quote on its own, without the Conversation around it, makes the stages miss things or hallucinate. Every quote must come **with its Conversation context**.

**Q4a. What context is kept with a quote, and for how long?**

Recommended:
- **Applies to** every piece of Journey evidence: Gap notes, Step Check evidence and step outcomes.
- **Kept with each quote:**
  - **The exchange around it:** Zeph's message it answered plus the messages just before and after (an Admin-set number, 6 to start), both sides, word for word.
  - **A one-line note** from the model on what it shows ("answered why they said yes to the manager; names fear of his annoyance").
- **Stored as a snapshot with the evidence**, not as links to messages. Messages are deleted by Message Retention, and ADR-0027 already keeps evidence quotes past retention, so the context must be kept the same way. It's removed with Delete My Data and Account Deletion.
- **Every later step is shown the quote + exchange + note** (stage planners, Step Check, Journey judging, Formulation calls), never the bare quote.

**Answer:** Agreed.

## Q5. What does each planner hand the Response Composer?

**Found in code:** today's Reply Plan (`core/reply_plan.py`) takes everything (Needs, Moves, memory, Threads, due Curiosities, Knowledge, Move Outcomes, Check-in kinds, Formulations, Life Areas, the Journey section) and returns one `PlannedReply` (Read, Need, Moves, picked Threads/Curiosities/Knowledge, Woven-in Check-in, theories).

Recommended:
- **The Casual Planner is today's Reply Plan, slimmed down:** Need, Moves, Read, Threads, Curiosities, Learning Aim, Woven-in Check-in, Knowledge, photos, plus the Journey nudge (Q3a). The Formulation and Journey step details are taken out.
- **Each stage planner returns its own form:**
  - the **step aim** for this reply (what to say or ask toward the step goal),
  - the **Read**, about the Formulation only,
  - **Knowledge of its stage's type only** (Understand: construct and mechanism; Reflect: concept; Act: practice, research-backed only, never made up),
  - the **pull-back** flag (Q3),
  - the **check step exit** flag (Q1b).

  There is no Need, Curiosity or Check-in.
- **One shared Reply Brief:** code turns any planner's form into one shape for the Composer (direction, aim, Read, Knowledge, Moves if any, tone). The Composer is unchanged in role and learns nothing about which planner ran, apart from the direction line.
- **Moves:** the Casual Planner keeps them. Stage planners get only the Moves that fit their stage (Admin-set per stage, e.g. Mirror, Get curious, Reframe for Understand), so Zeph's voice stays the same.

**Answer:** Agreed.

## Q6. What state does each direction keep, and where?

**Found in code:** a Reply Plan is saved per answered Message (`ReplyPlanRepository`), and each new one is shown the earlier ones in the Conversation. Journeys already keep `journeys`, `journey_steps` and `journey_asks`.

Recommended:
- **Director state, per reply:** a **Direction** record (direction, which Journey, reason, turns held, drift count). The Director sees the Conversation's earlier ones, so "stay unless there's a reason" has something to stand on.
- **Casual state:** as today. The Learning Aim is held across the Conversation and carried over a break. Curiosities are kept between Conversations. The Casual Planner's form is saved per reply, like the Reply Plan now.
- **Stage state is lasting and lives with the Journey, not the Conversation:** the step, its status, what's known (evidence with context, Q4a), what's missing, Gap notes and the recognition points met (Q1a). Each stage planner's form is saved per reply, and the next one in that stage sees the earlier ones **for that Journey**, even across Conversations, so it carries on where it left off.
- **A planner sees only its own earlier forms.** When Casual runs, it doesn't see the Understand Stage Planner's forms, and the other way round. The Director's record and the messages themselves are what tie the turns together.

**Clarification asked:** do all planners see the whole Conversation?

**Answer given:** every planner (and the Director) sees the same recent messages as today's Reply Plan: the last Admin-set hours across Conversations, up to an Admin-set cap, with Day Summaries for older ones. That includes turns handled by other directions. What stays private is each planner's **own thinking** (its earlier forms and its state). For older history, stage planners get their Journey's evidence with context (Q4a), and Casual gets memory, Life Threads and Day Summaries.

| | Recent messages | Its own earlier forms | Other planners' forms | Older history |
|---|---|---|---|---|
| Director | ✓ | ✓ (Direction records) | ✗ | ✗ |
| Casual | ✓ | ✓ (this Conversation) | ✗ | Memory, Threads, Day Summaries |
| Stage planners | ✓ | ✓ (this Journey, across Conversations) | ✗ | That Journey's evidence and context |

**Answer:** Agreed, with the clarification above.

## Q7. When is an Understand Journey made, and does it need an invitation?

**Found in code:** `STAGE_TIERS` puts the Understand stage under the Act Tier (it exists only for a Direct ask). Reflect and Act start with an invitation Curiosity.

Recommended:
- **Made with the Formulation:** when a Formulation is first written (Hypothesised), code makes its Understand Journey at Explore. Every Tier gets it, since Understand is the base Tier, so `STAGE_TIERS` changes to Understand → Understand Tier.
- **Explore needs no invitation.** Zeph doesn't say the hypothesis. It only asks about their life, which is what Casual already does. The Director can pick Understand-Explore at an opening when a gap fits what they're talking about.
- **Share is the invitation:** it opens with permission ("I've noticed something about how you handle people asking you for things, want to hear my theory?"). Yes → share it. "Not now" / a time → as with today's invitations. No → the existing "no" rules.
- **Limits stay as they are** (Admin-set): at most 1 Formulation being Shared or Validated at a time, 5 open per User. Explore can run for several at once, since it's quiet evidence-gathering.
- **The Share and Explore Formulation Curiosities are retired.** Their job moves to the Understand Journey steps.

**Answer:** Agreed.

## Q8. Cost and speed: how many model calls per reply?

Today: Understanding → Reply Plan → Reply, plus the Safeguard = 4 calls, about 30 to 40 seconds (ADR-0021).

Recommended:
- **New path:** Understanding → Director → one planner → Composer, plus the Safeguard = 5 calls. The planner replaces the Reply Plan, so the Director is the only extra call.
- **Code skips the Director when there's nothing to decide:**
  - Struggling or Safeguard → Casual.
  - The User has no Journey that could be picked or nudged, and the current direction is Casual → Casual.

  Early on, most Users have no Journeys, so they pay nothing extra.
- **The Director runs on a small, fast model** (Admin-set like every step). Its job is narrow, and its prompt is small because it gets no step details.
- **Step Check and Gap Match run after the reply is sent**, so the User never waits for them. Both only call the model when flagged (Step Check) or past the closeness bar (Gap Match).
- **Evals:** the Director and each planner get their own Eval sets, as ADR-0021 did for each step. *Evals cost money: they'll be planned in the PRD and run only with your go-ahead.*

**Answer:** Agreed.

## Q9. How do Journey Follow-ups and Check-ins fit with the Director?

Recommended:
- **A Journey Follow-up starts the direction:** when Zeph sends one (at the agreed time), code writes a Direction record for that Journey and step. The User's reply then starts in that stage, and the Director holds it unless the Understanding gives a reason not to (a "not now" → Casual, using today's Follow-up rules).
- **Woven-in Check-ins belong to Casual only.** Stage planners never weave one in, so a Journey talk isn't broken up by "how's the gym going?".
- **Check-ins sent on their own** keep their own decision, as today. A reply to one starts in Casual unless the Check-in was about a Journey.
- **A Follow-up due mid-Conversation** (already woven in today) is shown to the Director as a reason to switch to that stage at the next opening.

**Answer:** Agreed.

## Q10. Who handles a Direct ask?

**Found in code:** a Direct ask (an Act Tier User asking for help themselves, e.g. "what can I do about always saying yes?") is handled by the Reply Plan, which offers a choice. The "Start understanding" step exists only for the "another time" answer.

Recommended:
- **The Director spots it** (from the Understanding's "what they want") and, for an Act Tier User who isn't struggling, routes it to the **Act Stage Planner**, which makes today's offer from the Admin-edited lines.
- **The User's choice picks the next direction:**
  - **Look at why now** → a Formulation is made at once, and the Director switches to its Understand Journey (Explore, or Share if it's already ready).
  - **Another time** → that Understand Journey gets a Follow-up at their time. The "Start understanding" step is retired, since Understand Journeys now have real steps.
  - **Hear a theory** → Understand at Share.
  - **Practices now** → Act at Pick a practice.
- **Other Tiers:** Casual gives today's reply, never an upsell (as today).

**Answer:** Agreed.

## Q11. How do we move existing data and switch over?

Context: prod has been live since 22 Nov 2026 with one friend testing. No paying Users.

Recommended:
- **Existing Formulations get an Understand Journey** at the step that matches their status: Hypothesised → Explore, Exploring → Validate, Supported and relevant → Understand done (their Reflect or Act Journeys carry on as they are). Set aside → none.
- **Open Share and Explore Formulation Curiosities are deleted.** Their job is now the Journey steps. *What the friend loses:* any unasked "share a theory" or "explore" question waiting for them. The Formulations and their evidence are kept, so nothing learned is lost.
- **Existing evidence has no context snapshot** (Q4a). It's kept as a bare quote and marked "no context", and planners are told so.
- **Switch-over:** the old Reply Plan path stays until the new one is complete. An Admin-set **reply path** switch per User (old / new, default old) lets you try the new path on your own account first, then flip the friend, then everyone, then remove the old path.
- **Build order (tracer bullets):** Director + Casual Planner (should feel like today) → Understand Stage Planner + Step Check → Gap Match → Reflect Stage Planner → Act Stage Planner → Journey nudge → remove the old path.

**Answer:** No old/new path and no switch. Build the release, add or remove what's needed, and the release starts fresh for everyone. The old Reply Plan path is removed as part of the release.

**Q11a. What does "starts fresh" mean for existing data?**

Recommended: **wipe Journey-side data, keep what Zeph knows about the User.**
- **Wiped:** Formulations, their Observation links, Journeys, steps, asks, Follow-ups, Reflections, Change Plans, Share and Explore Curiosities, and Reply Plans.
- **Kept:** messages, Observations, Patterns, Life Threads, Memory Items, Life Map, User Portrait, Move Outcomes, and other Curiosities.
- Formulations are then rewritten under the new rules at the next Conversation end that has new Observations, each with a fresh Understand Journey.
- *What the friend loses:* any theory Zeph shared with them, any Reflection or Change Plan they made, and the "recognised" items on their Home page.

**Answer:** Keep Formulations too, then start fresh from there.

**Is keeping them a problem?** No, with one fix. Their statuses were set under the old, weaker bar ("said yes + 3 Observations"), which this release says isn't enough. So:
- **Kept as they are:** the hypothesis, the reasoning, the pinned Knowledge Version, missing evidence, exploration questions, and Observation links (supporting / contradicting / unclear).
- **Status and Journey reset:**
  - Hypothesised → Understand Journey at **Explore**.
  - Exploring or Supported and relevant → back to **Exploring**, with an Understand Journey at **Validate**. Zeph already shared it, so it carries on from there and gathers the three recognition points before it's recognised again under the new bar.
  - Set aside → stays Set aside, no Journey. A rejected one never reopens, as today.
- **Wiped:** Journeys, steps, asks, Follow-ups, Reflections, Change Plans, Share and Explore Curiosities, and Reply Plans.
- *What the friend loses:* their Reflections and Change Plans, and the "recognised" items on Home until each is recognised again under the new bar.

**Owner:** picks this approach, including sending Supported and relevant ones back to Validate.

## Q12. What happens to Learning Aims and Curiosities with purpose Journey?

**Found in CONTEXT:** a Learning Aim can have purpose Journey (a step taken becomes the Learning Aim). Curiosities can have purpose Journey (Share, Explore, invitations, step targets).

Recommended:
- **Learning Aims become Casual only:** purpose Life Map or Natural chat. Purpose Journey is removed, since a stage planner holds its step aim on the Journey itself (Q6).
- **Curiosities with purpose Journey:** only the Reflect and Act **invitations** stay (they're still delivered at openings by Casual and judged by Journey judging). Share and Explore go (Q7). No other Curiosity targets a Journey Step.
- **The keeping step at Conversation end** no longer writes Journey Curiosities from a missed next Move. Stage gaps live on the Journey, where Gap Match and the stage planner find them.

**Answer:** Agreed.

## Written from this grill

- `CONTEXT.md`: new section **Conversation Director** (Conversation Director, Direction, Planner, Reply Brief, Exit criteria, Step Check, Recognition points, Gap note, Drift, Journey nudge), plus dated notes on Reply Plan, Learning Aim, Curiosity purpose, Formulation, Journey and Journey Step.
- `docs/adr/0044-a-conversation-director-and-one-planner-per-direction.md`
- `docs/adr/0045-journey-steps-exit-mid-conversation-against-admin-written-criteria.md`
- Owner to-do after the PRD: edit the first-version Exit criteria and Planner prompts that Claude drafts.
- Next: `/to-prd` into `.scratch/conversation-director/PRD.md`.
