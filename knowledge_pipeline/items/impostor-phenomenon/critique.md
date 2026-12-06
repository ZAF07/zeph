# Critique: impostor-phenomenon — round 1 (re-run 2026-12-06)
Verdict: PASS
Lint: PASS

The first `./kp lint` run crashed on a Crossref HTTP 429 (rate limit). The re-run gave `impostor-phenomenon: PASS`.

This re-run added `version.origins` (2 entries), claims FC-023, FC-024 and FC-027, one limitation, six sources and `"links": {}`. The rest of the item is unchanged from the approved round 2. I audited the whole item again.

## Checklist
1. No overclaiming: PASS — The definition, explanation and mechanism are unchanged and still hedged ("clinicians describe", "clinical theory and has not been tested as a whole"). The new limitation ("Where it comes from is not known… never say a parent caused it") stays within FC-027. No "causes" rests on correlational data. FC-015, the contested claim, is written as a debate in limitation 7.
2. Claims match the ledger: PASS — Type and status match the ledger for all 11 claims. FC-023: same meaning as the ledger, with "small to moderate" and the recall caveat kept, and "don't single out a parent" in its limitations. FC-024: same meaning plus "Many already had these feelings before they started". That comes from the ledger Notes ("unexpectedly high" before entry), and it weakens the claim, not strengthens it. FC-027 is close to word for word. The evidence for each claim cites only sources the ledger lists for that claim, and each has at least one `supports`.
3. Indicators: PASS — There are 6, each something the person says or does, in everyday words. All are grounded in FC-001, FC-004, FC-005 and FC-007. None names the item. "Credits the good result to luck or overwork" and "waves away praise… saying they just fooled people" tell it apart from low self-esteem and perfectionism.
4. No diagnosis: PASS — It says "not a disorder or a diagnosis" twice. Zeph is told never to say "you have impostor syndrome" or to call someone "an impostor". The word "symptom" does not appear.
5. Plain English: PASS — Neuroticism, low self-esteem and perfectionism are each explained where they appear. No banned words. "Disorder" appears only in "It is not a disorder".
6. Limitations: PASS — There are 11. Look-alikes are named: low self-esteem, neuroticism, perfectionism, comparing yourself with others, and accurate doubt when new or lacking a skill. Three myths are corrected: the 70% figure, women only, and "the feeling proves you are competent". The new family-origin limitation carries FC-027.
7. Kindness: PASS — Nothing blames the person or their parents. Origin 1 says outright "never a cause or a reason to blame".
8. Operational: PASS — `applicability` gives concrete triggers. `explanation` lists what to explore. `limitations` say what not to assume (a real skill gap, no prevalence figures, person versus setting, no parent blame). It is narrower than the interpersonal-psychology framework.
9. Fit for Zeph (construct): PASS — Zeph can offer one gentle "maybe this is why", for example "success gets put down to luck, so it never counts as proof". Origins give a soft "where it might have come from" with the caveats built in.
10. Right type: PASS — `construct`. It is a lasting pattern measured as something people have more or less of.
11. origins: PASS —
    - Origin 1 (FC-023, a Supported `finding`, use with hedge). It is the best evidence there is on how this develops: recall studies from several independent labs whose questionnaires ask about childhood. The ledger accepted it as an origin with a hedge. `looked_like` is worded as a possibility ("often remember", "a possible route"). It names recall bias ("memories, which today's self-doubt can colour") and the self-esteem path (FC-027). It blames no parent and does not single one out. It adds no reasons or details beyond the claim, so it is not the researcher's draft that added "rarely got to feel a success was truly their own". A person can recognise it from their own past.
    - Origin 2 (FC-024, a Thin/emerging `finding`, use with hedge). It is the only before-and-after data. It is worded "may have grown" and says the feelings were often there before. It blames no one. One small stretch: "a first year at a hard school" generalises "medical school" (see notes). That stays within the claim's own wording, "much more demanding setting", so it is not a fail.
    - FC-025 (Thin) was rightly left out, and FC-026 (DO NOT USE) is absent.
12. reflection_questions: n/a
13. misreadings: n/a
14. steps: n/a
15. dose: n/a
16. signs_its_working: n/a
17. obstacles: n/a
18. not_when: n/a
19. Links: PASS — `"links": {}`, which is correct for a construct. The research's "Link candidates" says none.
20. No field of another type: PASS — The version keys are the standard fields plus `origins`. `content` is `{}`. No `reflection_questions`, `not_when` or similar is hidden anywhere.

## Failures to fix
None.

## Optional polish (not failures)
- `origins[1].looked_like`: "a first year at a hard school" could read as a childhood school, but the evidence is from adults at a medical school. "Such as a first year at medical school or on a very demanding course" would track FC-024 more closely.
- FC-023 evidence (yaffe-2023-review) `evidence_summary`: "a child's later impostor feelings". The word "later" suggests a time order the review does not show. "An adult child's impostor feelings" would be exact.
