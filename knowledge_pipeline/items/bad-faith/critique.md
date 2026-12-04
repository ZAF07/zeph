# Critique: bad-faith — round 2
Verdict: PASS
Lint: PASS

All 3 round-1 failures are fixed. `./kp lint bad-faith` passes. `./kp tier --audit bad-faith` passes (24 claims, 24 usable, 24 green-lit). I re-read item.json in full and re-ran every check.

How each round-1 failure was fixed:
1. `mechanism` now opens with "Sartre held that the given facts of a life are real and cannot be changed at will. Where some room for choice is still there, he thought noticing it brings the weight of choosing…". Limits now come before agency, and the new sentence is grounded in FC-019.
2. Indicator 6 now reads "wonders aloud whether 'I have to' is the whole story, and wants help sorting what is truly fixed from what they could choose". It describes what the person says and invites no verdict. Limitation 2 now bans "making excuses" alongside "in bad faith", "inauthentic" and "avoidant", "even when the person asks it of themselves; there, Zeph names the real limits first".
3. Limitation 10 now reads "no study testing it was found". This matches FC-016.

Sources are unchanged from round 1: same 14 keys, authors, years and DOIs. Earlier today I checked them against Crossref (all five DOIs) and the live SEP (five entries) and IEP (three entries) pages. All match, and no first name is guessed.

Owner's binding test, field by field:
- `framework`: identical to the existentialism block in `frameworks.json` (compared as parsed JSON). PASS.
- `definition`: facts the person did not choose come first, then choice. PASS.
- `explanation`: opens with real limits and Beauvoir on the oppressed. The question is offered only after the limits are acknowledged, as one the person can take or leave. PASS.
- `mechanism`: limits first, and "a philosopher's account …, not a tested process". PASS.
- `components`: facticity first. No judging words. PASS.
- `indicators`: all 6 are things the person says. None invites "in bad faith" or "making excuses". PASS.
- `applicability`: real limits are a gate, and the item is always a question to take or leave. PASS.
- `limitations`: constraints come first, it is a guess and never a verdict, suffering is not a choice, going along is not bad faith, and the person decides what a meaningful life is. PASS.
- Claims: FC-010 carries "Beauvoir did not say every limit excuses". FC-018 and FC-019 hold the conformity and suffering rules. PASS.

## Checklist
1. No overclaiming: PASS — every view is attributed to its thinker. There is no `finding` claim, and no study is said to test bad faith. The absence of studies is now worded as in the ledger.
2. Claims match the ledger: PASS — 9 green-lit claims (FC-001, 002, 005, 009, 010, 012, 016, 018, 019). `type` and `epistemic_status` are copied exactly. Each claim cites only sources the ledger lists for it, with `supports`. The hedges are carried.
3. Indicators: PASS — 6, in everyday words, and none names the item. Each is grounded:
   - 1, 2 and 5: FC-002.
   - 3: FC-018.
   - 4: FC-005.
   - 6: FC-001 and FC-002.

   Each fits this item better than its look-alikes:
   - the-absurd: its signs are meaning questions, and none of these are.
   - Learned helplessness: its signs are giving up after uncontrollable setbacks. Each bad-faith sign has a mark helplessness lacks: options the person names, a stated wish to change, a role they see differently, or a wish to sort fixed from chosen.
   - Self-deception: these signs are about the person's own room for choice, not biased belief in general.
4. No diagnosis: PASS — no clinical labels. "A match is a hypothesis about the moment, not a fact about the person."
5. Plain English: PASS — facticity, transcendence, freedom-in-situation, sincerity, self-deception, learned helplessness and the absurd are each glossed where they appear. No banned words.
6. Limitations: PASS — 10 entries. The look-alikes are named, all three myths (FC-021, 022, 023) are corrected, and Edwards's critique is included.
7. Kindness: PASS — "an ordinary pull everyone feels, not a rare flaw". Nothing blames the person.
8. Operational: PASS — the item says when to use it and when not (the limits are the main story, or someone is surviving harm), what to explore, and what not to assume. It is narrower than the framework.
9. Fit for Zeph: PASS — Zeph can name the real limits, then offer one gentle "is this a must, or a choice that's hard to own?".

## Failures to fix
None.
