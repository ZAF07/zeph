# Critique: safety-behaviours — round 2 (re-run 2026-12-06)
Verdict: PASS
Lint: PASS

(`./kp lint safety-behaviours`: PASS. `./kp tier --audit safety-behaviours`: PASS, 24 claims, 21 usable, 22 green-lit; the same 4 same-origin WARNs on FC-002, FC-007, FC-015, FC-016, none used in a new way.)

Round 1 asked for one fix: `version.mechanism` said the holding-back kinds "make someone seem more distant", which FC-013 didn't measure. It now reads "make someone seem more anxious and less likeable to the other person, at least in short lab conversations", which is FC-013's finding with its scope kept. Compared with round 1's text, nothing else in the item changed.

## Checklist
1. No overclaiming: PASS — the round-1 phrase now matches FC-013 ("more anxious and less likeable") and keeps the "short lab conversations" scope. The crediting loop is still hedged ("Researchers think", "tested directly only rarely", FC-006). The signal route still says "may" (FC-007). The contested point (FC-017) is written as contested. The origins limitation says "little is known", not "there is no research" (FC-022).
2. Claims match the ledger: PASS — all 13 claims (FC-001, 003–008, 013, 017, 019–022) are green-lit. Their kind and status are copied from the ledger, and each cites only that claim's ledger sources, with at least one `supports`. None is stronger than its ledger statement. The claims are unchanged since round 1.
3. Indicators: PASS — 8 indicators, each something a person says or does, in everyday words. Each is grounded in FC-003/FC-004, FC-006 (the "because I prepared" credit) or FC-017/FC-020 (the "never gets easier" dread). None names the item or uses jargon. Doing the act while staying ("at a party", "sit near the exit") tells it apart from avoidance.
4. No diagnosis: PASS — no clinical labels. A limitation says outright that using these habits is not a sign of an anxiety problem.
5. Plain English: PASS — "meta-analysis" is explained where it is used. No banned words.
6. Limitations: PASS — 7 limitations. The look-alikes (ordinary coping, avoidance) are named. The belief that all safety behaviours must be stopped is corrected (FC-017). The required "Little is known about how this develops" limitation is there.
7. Kindness: PASS — the explanation treats the habits as sensible from the inside, and says the aim is "to understand the habit with them, not to tell them to drop it". No blame of parents or upbringing.
8. Operational: PASS — `applicability` gives three situations Zeph can spot. `explanation` gives three things to explore. `limitations` say what not to assume: purpose decides it, no promises, never "others dislike you", no guessing where it came from. The item is narrower than the CBT framework and doesn't repeat it.
9. Fit for Zeph (mechanism): PASS — Zeph can offer one gentle "maybe the preparing is getting the credit, so the fear never gets tested" and check it against what the person says.
10. Right type: PASS — it is a causal "why" (what keeps the fear going), so `mechanism` is right.
11. origins: PASS — `origins: []`, and the fact-check really cleared no route. FC-023 and FC-024 are DO NOT USE, and none of the philosophy candidates (R-17 to R-19) meets the bar. The limitation opens with "Little is known about how this develops", tells Zeph never to suggest or guess where the habits came from, and rests on green-lit limitation FC-022.
12. reflection_questions: n/a — mechanism.
13. misreadings: n/a — mechanism.
14. steps: n/a — mechanism.
15. dose: n/a — mechanism.
16. signs_its_working: n/a — mechanism.
17. obstacles: n/a — mechanism.
18. not_when: n/a — mechanism.
19. Links: PASS — a mechanism has `"links": {}`. The research lists "Link candidates: none".
20. No field of another type: PASS — the only type field is `origins`. `content` is `{}`. Nothing was moved anywhere else.

## Failures to fix
None.

## Note (not a failure, carried from round 1)
- The fact-check ledger still has no line ruling on the philosophy candidates R-17 to R-20. The item isn't affected. If wanted, the fact-checker could add a short line under "Corrections to the Research" ruling R-17 to R-19 DO NOT USE as origins.
