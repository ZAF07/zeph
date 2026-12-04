---
name: source-tiering
description: How to tier sources and how much evidence each knowledge claim needs — the six tiers, the verdicts and the epistemic status each maps to, and the ledger shape the audit parses. Use when gathering sources, fact-checking claims, or auditing a ledger.
user-invocable: false
---

# Source tiering

**You do not judge a source's tier. You look it up.**

```bash
./kp tier <url-or-doi> [...]   # tier specific sources
./kp tier --dois <slug>        # check every DOI in a ledger with Crossref (real? retracted?)
./kp tier --audit <slug>       # the gate: exits 1 on any FAIL
```

The map is `tiers.yaml`, next to this file. It is the authority. A `doi.org` link is tiered by its publisher prefix (`10.1037` is the APA, so T1).

## The six tiers

| Tier | What it is | What it can carry |
|---|---|---|
| **1** | Peer-reviewed journals, meta-analyses, Cochrane reviews. Scholarly editions of primary philosophical and contemplative texts (Epictetus, the Pali Canon). | Anything. A `finding` claim **needs** one. |
| **2** | University presses, academic handbooks, peer-reviewed encyclopedias of philosophy (SEP, IEP), clinical guidelines. | A definition, mechanism or limitation. |
| **3** | NHS, APA public pages, Greater Good, quality science journalism. | Context only. Never the only support for a claim. |
| **4** | Interested parties: therapy training bodies, a researcher's own site, trade books. | Detail, with the interest named in Notes. |
| **5** | Wikipedia, Britannica, Simply Psychology, Verywell. | Finding real sources. Never evidence. |
| **6** | Blogs, Psychology Today blogs, Medium, YouTube, Reddit. | Leads and myths only. Unverified until traced upward. |

Special results:

- **CONTAINER** (doi.org with an unknown prefix, archive.org, ResearchGate, Google Books): tier the *item it holds* and write that tier. A journal PDF on ResearchGate is T1; a self-published PDF is T6.
- **UNKNOWN**: classify it in the claim's Notes with a one-line reason, **and add the domain to `tiers.yaml`** so the next item gets it for free.

## How much evidence a claim needs

- **Every usable claim:** at least one T1–T2 source.
- **A `finding`** (what studies found): at least one T1 source, the study or review itself.
- **Verdict `Solid`:** two or more sources, corroboration `independent`. Two papers by the same lab, or a review and the study it summarises, are `same-origin`.
- **Philosophy and contemplative claims** ("the Stoics taught…"): the primary text (T1) plus a scholarly reading of it (T2), so the claim says what the text says, not what a self-help book says it says.

## Verdict → epistemic status

The ledger's verdict decides the claim's `epistemic_status`. The audit enforces it.

| Verdict | `epistemic_status` | Means |
|---|---|---|
| Solid | `well_established` | Many independent sources agree; textbook-level. |
| Supported | `supported` | Good evidence, not yet broad agreement. |
| Contested | `contested` | Real sources disagree. The item must present both sides. |
| Thin | `emerging` (some data) or `theoretical` (an idea, little data) | Plausible but not established. |
| Myth | — | Widely believed, false. Only as a `limitation` claim ("often mistaken for…"), or not at all. |

## Rulings

`use` · `use with hedge` · `limitation only` · `DO NOT USE`. Only green-lit ids reach the item writer.

## Psychology-specific traps

- **Replication.** Check whether a famous finding replicated (ego depletion, power posing and many priming effects did not). A failed replication makes it `Contested` or a Myth.
- **Clinical samples.** A finding from people in treatment may not hold for everyone. Put that in Scope.
- **Self-report.** Questionnaire studies show links, not causes. Name this as the weakest link.
- **Pop-psych drift.** Terms like "gaslighting", "trauma response" and "narcissist" drift far from their research meaning. Tie the definition to the research use.
- **Retractions.** Never cite one. `./kp tier --dois` checks Crossref.

## Ledger shape

The audit parses this exactly. See `templates/fact-check.example.md`.

```
### FC-001 — <the claim as it may be stated>
- Kind: definition | mechanism | finding | limitation
- Verdict: Solid | Supported | Contested | Thin | Myth
- Epistemic status: well_established | supported | emerging | contested | theoretical
- Weakest link: <the step that limits it>
- Sources:
  - T1 | <url or https://doi.org/...> | <what this source actually supports>
- Corroboration: independent | same-origin | none
- Ruling: use | use with hedge | limitation only | DO NOT USE
- Notes: <alternatives; for a myth: the belief, where it came from, the correction>
```

Then `## Do-Not-Assert List`, `## Corrections to the Research` and `## Green-Light` (the binding list of usable ids).
