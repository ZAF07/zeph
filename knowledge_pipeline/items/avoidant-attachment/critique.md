# Critique: avoidant-attachment — round 3
Verdict: PASS
Lint: PASS

The one round 2 failure is fixed. The three evidence summaries now use degree wording: FC-001 "People higher in avoidance seek distance…", FC-007 "people higher in avoidance kept breakup thoughts away…", FC-012 "More avoidant partners showed more anger…". I searched the whole file for type wording. Every remaining use is either degree wording ("more avoidant people", "more avoidant adults", "highly dismissing people", "people high in avoidance") or appears inside a warning or myth correction ("never call the person… 'an avoidant'"; the myth "avoidant people don't have feelings"). A full re-audit of every field found no new failures.

Checks run:
- `./kp lint avoidant-attachment`: PASS. `./kp tier --audit avoidant-attachment`: PASS (26 claims, 23 usable, 23 green-lit).
- Sources: the same 19 as round 2, with the same DOIs and years. All 16 DOIs matched Crossref on authors and title in round 1. The APA dictionary entry (T2, "Updated on 11/15/2023") and the ECR-R page (Last-Modified 30 Jun 2005) years were checked against the live pages in rounds 1–2.
- Claims: 14, all green-lit. Ids, `type` and `epistemic_status` match the ledger. This is above the 4–7 aim, but justified, because each claim backs a separate sentence, mostly in `limitations`.
- `framework` block: unchanged, and lint confirms it matches frameworks.json.

## Checklist
1. No overclaiming: PASS — theory is framed as "the leading theory says" and "the theory suggests". FC-009 is "linked to… though most studies cannot show which comes first". FC-012 is "in one couples study". The contested calm (FC-007) is given both sides. FC-013 is "mainly theory still being tested". No "causes".
2. Claims match the ledger: PASS — every statement says the same as its ledger entry, no stronger. FC-008 ("had better mood and self-esteem… suggesting they still share the human need to belong") and FC-019 ("strong fear of rejection and criticism… real distress") are no stronger than the ledger. Each claim cites only the ledger's sources for that claim, with `supports`. Scopes stay inside the ledger: no New Zealand, no sex split, and no sample sizes for Fraley & Shaver 1997, Carvallo & Gabriel 2006 or Fraley 2015. "Israeli university students" and "students at a US university" are in the ledger. No Do-Not-Assert item appears.
3. Indicators: PASS — there are 6, all in everyday words, all things a person says or does, all grounded (FC-001 / ECR-R items, FC-012, FC-008, research signs), none naming the item. Indicator 2 carries the discomfort with leaning on someone, so it does not fit simply valuing independence. Indicator 5 carries FC-012's softening detail, so it is not a generic conflict reaction. Together they separate this item from anxious attachment, introversion and independence.
4. No diagnosis: PASS — avoidant personality disorder appears only to say this is not it, with "Zeph should never suggest the person has that disorder". No "symptoms".
5. Plain English: PASS — "dismissing"/"dismissive", "attachment anxiety", "meta-analysis", "diagnosed condition" and "Big Five" are explained where they appear. No banned words, and no "patient" or "client".
6. Limitations: PASS — there are 11. Look-alikes are named: anxious attachment, introversion, independence (hedged per FC-026), avoidant personality disorder, and the dismissive/fearful labels. All four myths are corrected (FC-021 to FC-024). Also covered: relationship-specific scores, the warning that a partner will not "fix" it, and the evidence-base limits.
7. Kindness: PASS — "needing room to breathe", "a way of coping that makes sense", "not a verdict on the person".
8. Operational: PASS — five triggers in `applicability`, four things to explore in `explanation`, and clear warnings about what not to assume in `limitations`. The item is narrower than the attachment-theory framework.
9. Fit for Zeph: PASS — Zeph could gently offer "maybe when someone gets close, part of you braces and wants room, and it could be worth looking at what that distance protects you from".

## Failures to fix
None.
