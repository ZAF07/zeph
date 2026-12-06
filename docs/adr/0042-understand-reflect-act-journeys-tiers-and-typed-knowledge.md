# Understand, Reflect, Act: Journeys, Tiers and typed knowledge

Status: accepted (the owner, 5 Dec 2026, understand-reflect-act grill). Built in part: typed knowledge (per-type fields, Knowledge Links, the Formulation search kept to constructs and mechanisms, the type rules in replies; issue 01, 6 Dec 2026), the Life Map (issue 03, 6 Dec 2026), Curiosity purposes (every new Curiosity has a purpose, a Goal and a target, checked by code; Learning Aims name theirs; issue 04, 6 Dec 2026) and Tiers (the everyone-default and per-User Tier, knowledge fields gated by Tier, the Plan pages and Pricing Copy; issue 05, 6 Dec 2026) the Journey core (Journeys and steps, the rules, the "start Reflect" invitation, steering in the Reply Plan, Journey judging, with Reflect Meaning wired; issue 06, 6 Dec 2026, ADR-0043) and Reflect (every Reflect step with its own knowledge fields and memory, a concept lens, Origins by one route near their Life Threads, Reflections, Home's "Your journey"; issue 07, 6 Dec 2026), Journey Follow-ups (issue 08, 6 Dec 2026), an Act Tier User asking for help directly (a Formulation made at once, an Understand Journey for "another time", an Act Journey started at "pick a practice"; issue 10, 6 Dec 2026) and Act (the "start Act" invitation after a Reflection, every Act step with its own knowledge fields, Change Plans, Follow-up times for each try and the Review, Reviews judged by meaning, Home's "Your change plans"; issue 09, 6 Dec 2026). The rest is not built. Decisions in full: `.scratch/understand-reflect-act/GRILL.md`. Builds on ADR-0038, ADR-0039 and ADR-0041 (the ERD's moves are Curiosities).

Zeph feels passive. It has the parts (Curiosities, Learning Aims, Check-ins, Formulations) but no destination: each Conversation is chosen locally, and nothing says what matters next for a User. In production most Curiosities have no Goal and none links to a Formulation, except Share ones (84 look-backs, 6 with a Goal). The knowledge base stores a type per item (construct, mechanism, practice, concept) that nothing reads, so 10 of 15 production Formulations rest on a practice or a concept and read as a description of what the User does, not a why.

We give Zeph three stages of help, each a paid **Tier**, each with a **Journey** Zeph steers through:

- **Understand** (construct, mechanism knowledge): Conversations → Observations → Patterns → Formulations → Supported and relevant.
- **Reflect** (concept knowledge): what it means for their life, where it came from, what it costs and gives, how it links to other Patterns, ending in a **Reflection** in the User's own words.
- **Act** (practice knowledge): choose a change, pick a practice, plan, try with **Journey Follow-ups** at times the User agreed, review; kept as a **Change Plan**.

Key rules:

- **Tiers sell features, not knowledge.** Every tier's replies may use every knowledge type, but code gates the stage columns by tier: Reflect columns (`origins`, `reflection_questions`, `misreadings`) only from Reflect, Act columns (`steps`, `dose`, `signs_its_working`, `obstacles`) only in Act. `not_when` (safety) is never gated.
- **Formulations link only construct or mechanism.** A concept is a lens, not a reason; any "why" inside a concept is its own mechanism item (the split rule). Knowledge is picked by fit across psychology, philosophy and mindfulness, never limited to one domain or framework.
- **Every knowledge field has a reader.** New per-type columns on `knowledge_versions` and a link table between items (a concept pairs with, a practice targets, a construct or mechanism). `knowledge_versions.content` stays bookkeeping. Existing knowledge gets new versions with the fields filled before release.
- **Journeys move through steps fixed in code.** One record per step; the step's goal becomes a Learning Aim or a Curiosity with purpose Journey. Several Journeys can be active (Admin-set); code orders their next steps and the Reply Plan picks one that fits an opening, or none.
- **Every Curiosity has a purpose** (Life Map or Journey), a Goal and a target; Learning Aims may also serve Natural chat. Code refuses one without them.
- **A Life Map**: fixed life areas, each with a "what a close friend would know" checklist; a Conversation-end step writes Known and Missing per touched area. Life Map gaps replace Fill a gap.
- **Journey Follow-ups are not Check-ins.** Sent at the exact time agreed, first in priority, outside Check-in limits; the Check-in step sees them and never repeats them.
- **An Act tier User can skip ahead** by asking for help, and a Formulation can be made at once from their own words (tied to one Observation, Exploring at once, never Supported until the usual rules are met).

## Considered Options

- **Gate knowledge types by tier.** Rejected: knowledge is the base for every tier; what is paid is the structured experience, so only the stage columns are gated.
- **Let Formulations use concepts.** Rejected: a lens offered before the User recognises the pattern is advice before understanding.
- **One active Journey per User.** Rejected: too strict; the number is an Admin setting.
- **Journey Follow-ups as a Check-in Kind.** Rejected: they would compete with Check-in limits and Due Times; the User chose the time.
- **A new Dashboard design.** Rejected: today's components are reused; Home becomes "Your journey" and Memories the Life Map.
- **Clean up existing wrong Formulations.** Rejected by the owner: existing data stays; the rules apply from release.

## Consequences

- Pricing Copy is renamed from Free, Plus, Pro to Understand, Reflect, Act. There is no billing yet: Admins set each User's Tier (default Understand).
- The knowledge pipeline must collect the new fields, in depth, and the links; every existing item is re-run and re-approved before release.
- Today's reply Moves and Move Outcomes stay; "What helps you" leaves the Dashboard. Whether Move Outcomes earn their model call is checked later.
- New Conversation-end work: the Life Map step, Journey step judging, Act Review judging. More model calls per Conversation end.
