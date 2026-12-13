---
name: item-craft
description: How to write a knowledge item for Zeph — who reads it, plain English, indicators in everyday words, no diagnoses, and the rules, minimum depth and good/bad example for each field of item.json, including the per-type fields and links. The single source of truth for field rules. Use when researching, writing or critiquing an item.
user-invocable: false
---

# Item craft

## Who reads this

Zeph, an AI companion, reads it in the middle of a chat with an ordinary person. What Zeph does with it depends on the item's `type`, one per stage of Zeph's help:

| Stage | Types | What Zeph does with it |
|---|---|---|
| **Understand** | `construct`, `mechanism` | Offers a possible *why* a person thinks, feels or acts a certain way (a "Formulation"), to explore with them. Only these two types are ever linked to a Formulation. |
| **Reflect** (planned) | `concept` | Once the person recognises a Formulation, helps them reflect on what it means to them. |
| **Act** (planned) | `practice` | Suggests something they can try to make the change they want. |

So:

- **Zeph never diagnoses.** Items are constructs, mechanisms, practices and concepts, never conditions ("anxious attachment", not "anxiety disorder").
- **Zeph matches a person's own words against `indicators`.** This field matters most.
- **Zeph must not overclaim.** Claims carry their epistemic status, and limitations say when the idea doesn't fit.

**Every field is operational, not encyclopedic.** A reader who already knows the idea doesn't need it. Zeph does. Each field must help Zeph decide **when to use it**, **what to look into**, and **when not to rely on it**. Be a little more detailed than a textbook one-liner, but not exhaustive.

## Two levels of knowledge

| Level | Responsibility |
|---|---|
| **Framework** (`frameworks.json`) | Helps Zeph understand and **choose** a lens. |
| **Knowledge item** (`item.json`) | Gives Zeph the **specific** concept, principle, mechanism or method, and how to investigate it. |

Don't repeat the framework in the item. The item is narrower and more concrete: what this one idea is, how it shows, how to explore it with a person, and where it stops fitting.

## Framework fields (for `frameworks.json` and new frameworks)

| Field | What it should communicate |
|---|---|
| `description` | What the framework proposes about human behaviour and its underlying mechanisms. |
| `purpose` | What Zeph can understand or investigate through this framework. |
| `limitations` | What the framework cannot adequately explain, and what Zeph should avoid assuming. |

`cognitive-behavioural-therapy` in `frameworks.json` is the reference example.

## Item, version and claim fields: what each should communicate

The same three questions run through every level: **when to use it**, **what to investigate**, **when not to rely on it**.

**`knowledge_items`**

| Field | What it should communicate |
|---|---|
| `name` | The idea, in the words most people would recognise. |
| `type` | What Zeph uses it for: what a person is like (`construct`), why they are like that (`mechanism`), a lens to reflect with (`concept`), or something to try (`practice`). |

**`knowledge_versions`**

| Field | What it should communicate |
|---|---|
| `definition` | Exactly what this idea is, sharp enough to tell it apart from its look-alikes. |
| `explanation` | How it looks and feels from the inside, why someone might do it, and what Zeph could explore with the person. |
| `mechanism` | Why it happens and what keeps it going: the short-term gain and the long-term cost. |
| `components` | The distinct parts Zeph can look for separately. |
| `indicators` | The everyday signs in what a person says or does that suggest this idea might fit. |
| `applicability` | When Zeph should reach for it: the situations and what the person says. |
| `limitations` | What it can't explain, what it's confused with, and what Zeph should avoid assuming. |
| `aliases` | Other names a person or source might use, so Zeph recognises it. |

**`knowledge_claims`**

| Field | What it should communicate |
|---|---|
| `statement` | One thing Zeph may say or rely on, worded no stronger than the evidence. |
| `type` | Its role: what it is (`definition`), why it happens (`mechanism`), what studies found (`finding`), or where it stops holding (`limitation`). |
| `epistemic_status` | How much weight Zeph can put on it. |
| `scope` | Who and what situations it holds for, so Zeph knows how far to trust it for this person. |
| `limitations` | Caveats specific to this claim that Zeph should keep in mind. |

## Views are worded as views, in every field (owner's decision, 2026-12-06)

Anything that rests on a philosopher's, a tradition's or a theorist's account, not on tested evidence, is worded as their view, in **every** field: `definition`, `mechanism`, `explanation`, `applicability`, `origins`, `limitations`, the per-type fields and each claim's `statement`. Say whose view it is ("On Seneca's view…", "Horney argued…", "The early Buddhist texts teach…"), never state it as fact, and keep its claim at the epistemic status the ledger gives (usually `theoretical`). A limitation says it is a view, not a finding. Tested findings keep the evidence wording rules in "Claims".

- Good: "On Epictetus's view, some things are up to us and some are not; Graver reads this as a way to spend effort where it can count."
- Bad: "Some things are up to us and some are not, so worrying about the rest is wasted effort." (states a philosopher's view as fact)

## Plain English

- Write for a bright 15-year-old. Any term you can't avoid is explained in the same sentence.
- Short sentences. No "individuals", "utilise", "maladaptive", "salient" or "affect" (as a noun).
- Say "people", "they", "someone". Never "the patient" or "the client".

**This skill is the single source of truth for field rules.** The researcher, fact-checker, item-writer and item-critic point here and carry no field rules of their own. `./kp lint` checks the same rules (`scripts/item_rules.py`); if the two ever differ, lint wins and this file is fixed.

## Fields (see `templates/item.example.json` and `templates/type-fields.example.json`)

**`item.slug`**: lowercase kebab-case, the same as the folder name, never changed. **`item.type`**:

The type follows **what Zeph uses the item for**, not which school it comes from.

- `construct`: a lasting pattern in how a person is: *what they are like* (`perfectionism`, `anxious-attachment`)
- `mechanism`: a causal claim about *why* someone thinks, feels or acts a certain way, that what they say could support or contradict. From any school, philosophy and contemplative traditions included (`rumination`, `mind-reading`)
- `concept`: a lens or value to reflect with: *what it could mean to them* (`amor-fati`, `impermanence`)
- `practice`: something a person can do (`urge-surfing`, `body-scan`)

**An idea with both a "why" and a lens becomes two items.** Many philosophical ideas hold a causal claim and advice at once. Split them, each with the same framework:

| Idea | `mechanism` item (the why) | `concept` item (the lens) |
|---|---|---|
| Dichotomy of control | "Trying to control the uncontrollable": distress comes from trying to control what isn't ours | "Dichotomy of control": judge yourself only on what is yours to control |
| The second arrow | Suffering is added by how we react to pain, not only by the pain | Notice the second arrow and let it pass |

When the idea is only a "why" (e.g. bad faith: lying to yourself to escape a choice), it is just a `mechanism`.

**Spin-offs: a lens becomes a concept, something to try becomes a practice (owner's decision, 2026-12-06).** This applies to every item's research, whatever its type. When a source behind an item also offers a way of seeing (a lens, not a cause), that lens is **not** put in the item: it becomes a separate `concept` that `pairs_with` the constructs and mechanisms it helps reflect on. When a source offers something to try (a technique, exercise or habit), it becomes a separate `practice` that `targets` them. The researcher and fact-checker flag these as "Spin-off candidates" (lens or practice, source, the items it would link); they go to the owner in a batch (`find-items`) and are never built without the owner's pick. Example: Rousseau's account of how comparing takes hold is an origin of `social-comparison`; his idea of amour-propre is a concept that pairs with it. Approved items need no new version: the link lives on the new concept or practice.

**`framework`**: copy the block for your framework from `../src/companion/seed/approved_knowledge/frameworks.json` **exactly**. Lint fails on any difference.

**`definition`**: one or two sentences. What it is, precisely enough to tell it apart from its look-alikes.

**`explanation`**: three to five sentences. What it looks like from the inside, why someone might do it, and **what Zeph could explore with the person** (the questions this idea opens up). Kind, never judging.

**`mechanism`** (required for `construct` and `mechanism`): *why the behaviour keeps happening*. Usually a loop: what it gives in the short term, and what it costs over time. For a practice or concept, say how it is thought to work, or leave it empty.

**`indicators`**: at least 3, ideally 4–6. Each is an everyday sign in what a person **says or does**, the way a friend would notice it.

| Good | Bad (why) |
|---|---|
| `redoes work that is already good enough` | `high perfectionistic strivings` (jargon) |
| `says "they must think I'm useless" after a short reply` | `engages in mind-reading` (names the item) |
| `cancels plans at the last minute to avoid feeling anxious` | `has anxiety` (a feeling, not a sign; close to a diagnosis) |
| `keeps replaying an argument hours later` | `is a ruminator` (a label, not something they do) |

- Start with a verb or "says…". Use concrete situations: work, friends, family, partners, health, money.
- Each indicator must follow from a green-lit definition or mechanism claim. Don't invent signs the research doesn't support.
- Make them distinct from look-alikes. "Says no to plans" fits many items; "says no to plans and feels relief, then lonely" is specific.
- Write what can be seen or heard, not a guess at why. "Gives in so their partner won't be upset" is fine when the person says that is why; "gives in to avoid conflict" as a reading of bare behaviour is not.
- Keep the context that tells the sign apart from ordinary behaviour. "Splits bills to the cent" is normal for many flatmates; "splits bills to the cent and feels wronged when a friend doesn't" is the sign.
- For a practice or concept, the indicators are signs the idea **fits the moment**: e.g. for `urge-surfing`, "says they keep giving in to a craving they want to stop".

**`components`**: the parts research names (e.g. the three parts of self-compassion), as `{name, description}`. Otherwise `[]`.

**`applicability`**: when Zeph should reach for this item: the situations, and what the person says that makes it worth considering.

**`limitations`**: at least 1, usually 2–4. What this item can't explain, **what it is often confused with**, and **what Zeph should avoid assuming** (e.g. "a person checking their phone for replies may simply be waiting on something important"). A match is a hypothesis, never a fact about the person. Include any Myth from the fact-check here as a correction.

**`aliases`**: other names people use, including everyday and American spellings.

**`content`**: `{}` unless there is something extra worth keeping.

**`examples`** and **`look_alike_questions`**: on every type; see "Examples and look-alike questions" below.

## Per-type fields

Each type has extra fields under `version`, read by one stage of Zeph's help. An item has **all** of its type's fields and **none** of another type's. Lint fails both a missing field and a field that belongs to another type.

| Type | Must have | Must not have |
|---|---|---|
| `construct`, `mechanism` | `origins` | every other field in this section |
| `concept` | `reflection_questions`, `misreadings`, `not_when` | `origins`, `steps`, `dose`, `signs_its_working`, `obstacles` |
| `practice` | `steps`, `dose`, `signs_its_working`, `obstacles`, `not_when` | `origins`, `reflection_questions`, `misreadings` |

The exact shapes are in the templates: `item.example.json` (a mechanism, with `origins`) and `type-fields.example.json` (the `concept` and `practice` blocks). Copy the shape exactly; add no other keys.

**Depth rule for every field below.** Each part marked "6+ words" must be a full thought of at least 6 words. A part that is a label ("Stress.", "Keep going.") fails lint. Write what a person would need to hear to recognise it or do it.

**`fact_check_id`.** `origins`, `dose` and `not_when` each rest on evidence. Their `fact_check_id` names one claim in this item's own `claims` (so it is green-lit in `fact-check.md`). An origin or a dose rests on a `finding` claim; a `not_when` rests on a `limitation` claim (lint fails any other claim type). One claim may back several entries.

### `origins` (construct, mechanism) — read by Reflect, "where did this come from?"

Every common route by which this tends to develop that holds up — aim for at least 2; there is no upper limit (owner's decision, 2026-12-06).

**Fewer only when the evidence isn't there (owner's decision, 2026-12-06).** 0 or 1 entries is allowed only when the fact-check cleared no more. Never pad a route to reach 2. Then one of `limitations` must say **"Little is known about how this develops"**, followed by what that means for Zeph: it never suggests or guesses where the pattern came from beyond the routes listed. Rest that limitation on a green-lit `limitation` claim. Lint fails an item with fewer than 2 origins and no such limitation. Reflect skips its "where did this come from?" step when `origins` is empty, and offers only the listed routes when there is one.

**Both angles, always (owner's decision, 2026-12-06).** Research origins from psychology (studies) **and** from philosophy or contemplative traditions, every time — not philosophy only as a fallback. Different perspectives give Zeph more awareness of where a pattern can come from. Include every cleared route from each angle; never drop one to make room. A route from either angle must meet the same bar below.

What counts as a route: evidence about how **this** pattern develops — something earlier in life (longitudinal, developmental, experimental, or adults recalling childhood, hedged with the recall bias) linked to the pattern itself. Not a same-time correlate, not a chain of two separate links, not a neighbouring idea. A philosopher's account counts only with a primary text plus a scholarly reading that speaks to this pattern (Thin/theoretical, worded "on this philosopher's view…").

Each entry:

| Part | Rule |
|---|---|
| `route` | The route in a few words. |
| `looked_like` | 6+ words. What it looked like in the person's life back then, concrete enough that they could say "yes, that was my house". Worded as a possibility ("often", "can"), never as a cause. |
| `fact_check_id` | A `finding` claim of this item. |

Good:
```json
{"route": "Praise tied to results", "looked_like": "Attention and warmth at home came mostly after good marks or wins, so doing well started to feel like the way to be loved.", "fact_check_id": "FC-005"}
```
Bad:
```json
{"route": "Childhood", "looked_like": "Bad parenting causes it.", "fact_check_id": "FC-001"}
```
Why bad: the route names no route; `looked_like` is 4 words, blames, and states a cause; FC-001 is the definition claim, not a finding about development.

### `reflection_questions` (concept) — read by Reflect, asked one at a time

4 to 6 open questions. Each entry:

| Part | Rule |
|---|---|
| `question` | Ends with "?". Open: its first word is what, how, where, when, which or who (or a contraction such as "what's"). Lint fails any other first word, so a yes-or-no question ("Do you…", "Is it…", "Could you…") never passes. Not "why": it can sound like blame. Never leads to an answer. |
| `about` | 6+ words. The part of the concept this question opens up. Every question is tied to a different part. |

Good:
```json
{"question": "What part of this situation is actually yours to decide?", "about": "Sorting what is up to you from what is not."}
```
Bad:
```json
{"question": "Don't you think you should let go of what you can't control?", "about": "Control."}
```
Why bad: yes-or-no opener; it tells the person the answer; `about` is one word.

### `misreadings` (concept) — read by Reflect, so Zeph never passes on the wrong version

2 or more common wrong readings of the idea. Each entry:

| Part | Rule |
|---|---|
| `misreading` | 6+ words. The wrong reading, as people really say it. |
| `correction` | 6+ words. What the idea says instead. |

Good:
```json
{"misreading": "It means you should stop caring how things turn out.", "correction": "You can still want a good outcome and work for it; the idea is only about what you judge yourself on."}
```
Bad:
```json
{"misreading": "Stoics have no feelings.", "correction": "Not true."}
```
Why bad: both parts are under 6 words, and the correction doesn't say what is true.

### `steps` (practice) — read by Act, given to the person to do

2 or more steps, in order. A person must be able to follow every step **without looking anything up**. Each entry:

| Part | Rule |
|---|---|
| `do` | 6+ words. What to do, in plain words. No technique names left unexplained. |
| `how_long` | How long this step takes ("about 2 minutes", "each time it happens"). |
| `notice` | 6+ words. What to pay attention to while doing it. |

Good:
```json
{"do": "Move your attention slowly from your toes up to the top of your head, one part at a time.", "how_long": "about 8 minutes", "notice": "Any warmth, tightness or tingling in each part, without trying to change it."}
```
Bad:
```json
{"do": "Do a body scan.", "how_long": "", "notice": "Sensations."}
```
Why bad: `do` names the technique and doesn't say how; no `how_long`; `notice` is one word.

### `dose` (practice) — read by Act, for the plan and the Review

One object, not a list:

| Part | Rule |
|---|---|
| `how_long` | How long one go takes ("10 minutes"). |
| `how_often` | How often ("once a day", "each time the urge comes"). |
| `try_for` | How long to keep it up before judging it ("2 weeks"). |
| `fact_check_id` | A `finding` claim of this item: the protocol or trial the dose comes from. |

Good:
```json
{"how_long": "10 minutes", "how_often": "once a day", "try_for": "2 weeks", "fact_check_id": "FC-004"}
```
Bad:
```json
{"how_long": "a while", "how_often": "regularly", "try_for": "", "fact_check_id": "FC-001"}
```
Why bad: "a while" and "regularly" can't be planned; `try_for` is empty; FC-001 is the definition, not a finding about dose.

### `signs_its_working` (practice) — read by Act's Review

3 or more sentences, each 6+ words. Each is a change the person could notice and say in a chat, the way `indicators` are written.

Good: `"They can stay with an uncomfortable feeling a little longer before reacting."`
Bad: `"Reduced stress."` (2 words, a measure and not something they would notice or say)

### `obstacles` (practice) — read by Act's follow-ups

2 or more things that commonly get in the way. Each entry:

| Part | Rule |
|---|---|
| `obstacle` | The obstacle in a few words. |
| `feels_like` | 6+ words. What it feels like from the inside. |
| `way_through` | 6+ words. One way through it that the person can do. |

Good:
```json
{"obstacle": "Falling asleep", "feels_like": "They drift off halfway through and wake up feeling they did it wrong.", "way_through": "Try it sitting up, or earlier in the day; dozing off is common and not a failure."}
```
Bad:
```json
{"obstacle": "Motivation", "feels_like": "Hard.", "way_through": "Keep going."}
```
Why bad: `feels_like` and `way_through` are labels; "keep going" is not a way through.

### `not_when` (concept, practice) — the safety note; every tier's replies read it

1 or more situations where the idea or practice isn't right for someone. Each entry:

| Part | Rule |
|---|---|
| `situation` | 6+ words. When not to use it, in terms of what Zeph can see in the chat. |
| `why` | 6+ words. Why not, and what Zeph does instead. |
| `fact_check_id` | A `limitation` claim of this item. |

Good:
```json
{"situation": "Paying attention to the body brings up panic or memories of trauma.", "why": "Close attention to the body can make this worse; stop, and suggest they talk to a professional before trying again.", "fact_check_id": "FC-003"}
```
Bad:
```json
{"situation": "Contraindicated in some populations.", "why": "Risk.", "fact_check_id": "FC-003"}
```
Why bad: jargon; Zeph can't tell from a chat who "some populations" are; `why` is one word and says nothing to do.

## Examples and look-alike questions (every type)

Every item, of every type, has `examples` and `look_alike_questions` under `version`. Only the Understand Stage Planner reads them: they show it what using the idea well looks like, and how to check the idea fits before running with it. The reply never sees them. They add **no new facts**: they rest on what the item already says, so they need no research, sources or fact-check (grill Q10–Q13, 13 Dec 2026).

The app reads exactly these keys. A missing or empty key, or a value that isn't text, breaks every read of the item, so lint fails it.

### `examples` — 3 worked replies, each on its own Move

Exactly 3 entries. Each entry:

| Part | Rule |
|---|---|
| `move` | One of the Understand Moves: `Explain`, `Reframe`, `Challenge`, `Observe`, `Synthesise`, `Get curious` (how Zeph asks on a Journey; there is no "Ask"). The names match the Journey Moves in `../src/companion/seed/moves.yaml`. Each example on a **different** Move. |
| `user` | A short line a person might really send, in everyday words. Each example in a **different situation** (work, family, partner, friends, health, money…). |
| `good` | 6+ words. A reply that teaches the "why" plainly, in Zeph's voice. It **never names the idea unasked**, never breaks one of the item's `limitations`, and asks about their life only when that helps. |
| `bad` | A reply showing a real failure: labelling them, lecturing, pinning the idea on them as fact, stating a fact the item doesn't hold, or asking what they already said. Never a straw man. |
| `why` | 6+ words. One line: what the good one does that the bad one doesn't. |

- **A practice's examples only explain** how the practice is thought to work or why it might fit. Never "try this": suggesting it is Act's job.
- **No new facts.** A good reply says nothing the item's definition, explanation, mechanism or claims don't already hold. No numbers, no "studies show".
- **Examples show the shape, not the words.** Vary the situations so the planner doesn't copy a line.

**From the calibration batch (13 Dec 2026).** The owner approved the six calibration items with no notes. The critic sent all six back in round 1 for the same few mistakes, so avoid them from the start:
- **Every good reply teaches a "why", even on Get curious or Challenge.** One plain clause from the item before the question ("Being sure of a no ahead of time can feel like protection…"). A bare question teaches nothing.
- **Offer a reading, then check it.** Never state their motive or feeling as fact ("sorting it out alone felt safest"); say "for some people…", "I wonder if…", then ask. Leave room that the other person really did mean it.
- **Don't add what they didn't say.** No feeling, number or detail beyond their line ("most of your day" when they said "40 times").
- **No guessed gender.** In `why` lines and replies, a partner or friend the person names stays "them" unless the person said otherwise.
- **Look-alike questions offer both sides evenly.** Not "Who else do you…" (assumes the pattern), not "…or do you also…" (leans to one answer), not evidence in one direction only ("what else has she done that shows…"). Each answer must point to a different idea; check the item's own indicators don't make every answer point to this one.
- **Start a question with "What is…" or "What's…"**: both pass lint.

Good:
```json
{"move": "Explain", "user": "When she wants to talk about us I just go quiet. I need space.", "good": "A lot of people feel that pull when someone gets close: part of you tenses and wants room, as if leaning in is risky. What happens in you right when she starts that talk?", "bad": "That sounds like avoidant attachment.", "why": "The good reply teaches the why from the item and asks about their life; the bad one labels them."}
```
Bad:
```json
{"move": "Guide", "user": "I struggle with intimacy due to my attachment style.", "good": "Try to open up more.", "bad": "No.", "why": "Bad."}
```
Why bad: Guide isn't an Understand Move; the User line is jargon nobody texts; the good reply is advice in 4 words that teaches nothing; the bad reply is no real failure; `why` says nothing.

### `look_alike_questions` — 2 to 4 ways to tell it apart

Each comes from one of the item's `limitations` that says what the idea is often confused with or "not the same as". Each entry:

| Part | Rule |
|---|---|
| `question` | An open question about the person's own life that would tell the two apart. Starts with what, how, where, when, which or who (or a contraction such as "what's"), and ends with "?". |
| `tells_apart_from` | The look-alike it separates this item from, named the way the limitation names it. |

Good:
```json
{"question": "How do you feel once you have that space: relieved and settled, or still uneasy about the closeness?", "tells_apart_from": "simply needing time alone"}
```
Bad:
```json
{"question": "Are you avoidant?", "tells_apart_from": "other things"}
```
Why bad: yes-or-no, names the item; `tells_apart_from` names nothing from the limitations.

## Links

`links` sits at the top level of `item.json`, next to `version`. It links this item to the constructs and mechanisms it helps with, **by slug**.

| Type | Key it may use | Points to |
|---|---|---|
| `concept` | `pairs_with` | the constructs and mechanisms this lens helps a person reflect on |
| `practice` | `targets` | the constructs and mechanisms this practice helps change |
| `construct`, `mechanism` | none: write `"links": {}` | — |

Good (a concept):
```json
"links": {"pairs_with": ["perfectionism", "rumination"]}
```
Bad (a practice):
```json
"links": {"pairs_with": ["Perfectionism"], "targets": ["amor-fati", "stress"]}
```
Why bad: a practice has no `pairs_with`; "Perfectionism" is a name, not a slug; `amor-fati` is a concept, and a link points only to a construct or mechanism; `stress` is not an item.

List the slugs that exist, with their types: `./kp items`.

Rules lint checks:
- A concept uses only `pairs_with`; a practice only `targets`; a construct or mechanism has no links.
- Every slug is an item that exists in `items/` or the local database, and is a `construct` or `mechanism`.
- An item never links itself.

Link by fit, not by school: a Stoic concept may pair with a CBT mechanism. Link only where the research or the idea itself supports the fit; an empty list is better than a guess.

## Claims

- One statement per claim, **under 300 characters**, plain English.
- **Only green-lit ids from `fact-check.md`.** `fact_check_id`, `type` (= the ledger's Kind) and `epistemic_status` copy the ledger exactly.
- At least 1 `definition` and 1 `limitation` claim. Aim for 4–7 claims.
- Each claim's evidence cites only sources the ledger lists **for that claim**, with `stance: supports` on at least one.
- A Contested claim is written as contested ("Some studies find…, others don't").
- Use `scope` to say who the claim holds for (e.g. "adults in studies of couples", "mostly student samples"), so Zeph knows how far to trust it for this person.
- `source_locator`: page, section or chapter. `source_excerpt`: a short quote under 300 characters, or `null`. Short quotes only, for copyright.

## Sources

- `doi` is the bare DOI (`10.1037/...`), lowercase is fine. `url` is required (use `https://doi.org/<doi>` when that's all there is).
- `type`: `journal_article`, `review`, `meta_analysis`, `book`, `book_chapter`, `guideline` or `website`.
- Never a `retracted` source.

## English only.
