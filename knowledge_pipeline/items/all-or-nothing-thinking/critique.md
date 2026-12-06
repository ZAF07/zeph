# Critique: all-or-nothing-thinking — round 3 (re-run 2026-12-06)
Verdict: PASS
Lint: PASS

Light re-run, round 3 (last round). Round 2 asked for one fix: remove "mainly" from `origins[0].looked_like`. The writer changed only that text. `./kp lint` passes and `./kp tier --audit` passes (29 claims, 19 usable, 19 green-lit). The rest of the item is the same as round 2, and I re-checked all of it.

The fix is right. `looked_like` now says the survey found the link "in two of the three parts it measured (preferring clear-cut answers and profit-and-loss thinking)". That matches the FC-016 ledger statement word for word, ranks neither part, and keeps "a link, not a cause".

## Checklist
1. No overclaiming: PASS. Definition, explanation and mechanism are hedged. The relapse loop is "likely but has not been tested". Nothing says this thinking causes low mood, weight regain or relapse. The contested borderline-personality claim is written as contested.
2. Claims match the ledger: PASS. All 12 claims are green-lit, with type and status copied exactly. Each cites only sources the ledger lists for it, with at least one `supports`. FC-016 and FC-023 match their ledger statements.
3. Indicators: PASS. 6 everyday says-or-does signs, each grounded in FC-001, FC-005 or FC-007. None names the item or uses jargon. The "B+ is a failure", "I've blown it" and "ruined by one moment" signs set it apart from overgeneralization and catastrophising.
4. No diagnosis: PASS. No labels or "symptoms". Borderline personality appears only as a "never link" rule.
5. Plain English: PASS. CBT is explained where it is used; the questionnaire is named and explained. No banned words.
6. Limitations: PASS. 6 limitations. Look-alikes named (perfectionism, catastrophising, labelling, overgeneralization). Myths corrected ("always/never" words, "drives success", "always a fault").
7. Kindness: PASS. Nothing judges or blames. The origin and the "little is known" limitation pin the habit on no one.
8. Operational: PASS. Applicability gives clear triggers in the person's words. Limitations say what not to assume, including where the habit came from. Much narrower than the CBT framework.
9. Fit for Zeph, by type: PASS. Zeph can offer one gentle "maybe the B+ landed in the 'failed' box" and explore the middle ground.
10. Right type: PASS. `mechanism` fits: two-box judging is offered as a "why" behind self-criticism and giving up.
11. origins: PASS. One origin, and the fact-check cleared no more: every other development lead (FC-017, FC-018, FC-020, FC-021, FC-022, FC-024 to FC-027) is DO NOT USE, FC-028 is limitation-only, FC-029 is not green-lit, and FC-019 is barred from `origins`. The required limitation opens with "Little is known about how this develops", rests on green-lit limitation FC-023, and tells Zeph never to guess an origin beyond the one listed (and never trauma or abuse). `origins[0]` rests on FC-016, a green-lit `finding` about earlier life. It is a scene a person could recognise, hedged ("could feel unsafe", "a link, not a cause"), blames no one, and now stays within its claim.
12. reflection_questions: n/a
13. misreadings: n/a
14. steps: n/a
15. dose: n/a
16. signs_its_working: n/a
17. obstacles: n/a
18. not_when: n/a
19. Links: PASS. `"links": {}` is right for a mechanism.
20. No field of another type: PASS. Only `origins` among per-type fields; `content` is `{}`. Nothing moved to get past lint.

## Failures to fix
None.
