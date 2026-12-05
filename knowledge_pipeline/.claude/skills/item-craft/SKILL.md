---
name: item-craft
description: How to write a knowledge item for Zeph — who reads it, plain English, indicators in everyday words, no diagnoses, and the rules for each field of item.json. Use when writing or critiquing an item.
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

## Plain English

- Write for a bright 15-year-old. Any term you can't avoid is explained in the same sentence.
- Short sentences. No "individuals", "utilise", "maladaptive", "salient" or "affect" (as a noun).
- Say "people", "they", "someone". Never "the patient" or "the client".

## Fields (see `templates/item.example.json`)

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
- For a practice or concept, the indicators are signs the idea **fits the moment**: e.g. for `urge-surfing`, "says they keep giving in to a craving they want to stop".

**`components`**: the parts research names (e.g. the three parts of self-compassion), as `{name, description}`. Otherwise `[]`.

**`applicability`**: when Zeph should reach for this item: the situations, and what the person says that makes it worth considering.

**`limitations`**: at least 1, usually 2–4. What this item can't explain, **what it is often confused with**, and **what Zeph should avoid assuming** (e.g. "a person checking their phone for replies may simply be waiting on something important"). A match is a hypothesis, never a fact about the person. Include any Myth from the fact-check here as a correction.

**`aliases`**: other names people use, including everyday and American spellings.

**`content`**: `{}` unless there is something extra worth keeping.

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
