# Critique: intolerance-of-uncertainty — round 2 (re-run 2026-12-06)
Verdict: PASS
Lint: PASS

Light re-run audit, round 2. Both round-1 failures are fixed. Only `origins[0]` and `origins[2]` changed. The rest of the item is the same as in round 1, and it still passes. `./kp tier --audit` passes (31 of 31 claims green-lit). The only warning is the existing same-origin note on FC-026, which does not block.

## Checklist
1. No overclaiming: PASS — the mechanism and limitations say "may contribute", never "causes". Limitation 8 says the routes "show links, not causes". Contested FC-002 is written as contested. The revised origins now say no more than their claims.
2. Claims match the ledger: PASS — FC-027, FC-028, FC-029 and FC-031 mean the same as their ledger statements, or a little less. Type and status are copied exactly. Each claim cites only sources the ledger lists for it.
3. Indicators: PASS — unchanged. Six everyday signs, each grounded in FC-004, FC-026 or FC-007. No jargon. Together they tell this trait apart from worry and from expecting the worst.
4. No diagnosis: PASS — no clinical labels. The item says it is "a sliding scale ... not a diagnosis".
5. Plain English: PASS — the revised origins are plain and use no banned words.
6. Limitations: PASS — 8 entries. Look-alikes are named and myths are corrected. Limitation 8 covers FC-031 and rules out blaming a parent.
7. Kindness: PASS — nothing judging. The revised origin 3 describes what the child did without blaming the child or the parent.
8. Operational: PASS — applicability, explanation and limitations tell Zeph when to use the item, what to explore and what not to assume. The item is narrower than the CBT framework.
9. Fit for Zeph (construct): PASS — Zeph can offer one gentle "maybe not knowing is the hard part" and check it against what the person says.
10. Right type: PASS — a lasting trait, so `construct`.
11. origins: PASS — round-1 failures fixed. (a) `origins[0]` (FC-029): the route is now "An easily upset, less cheerful toddler", and `looked_like` says "got upset or frustrated quickly and shown less cheer and eagerness to join in". That matches "more easily upset and less cheerful and outgoing". The slow-to-settle detail is gone. (b) `origins[2]` (FC-028): "and keeping them cheerful" is removed. It now says "either bossing them around or looking after them", which matches the claim. `origins[1]` (FC-027) is unchanged and within its claim. All three are worded as possibilities ("may have", "can go with", "in one US study" / "in one small study"), none blames anyone, and each `fact_check_id` is a green-lit `finding` about development.
12. reflection_questions: n/a — construct.
13. misreadings: n/a — construct.
14. steps: n/a — construct.
15. dose: n/a — construct.
16. signs_its_working: n/a — construct.
17. obstacles: n/a — construct.
18. not_when: n/a — construct.
19. Links: PASS — a construct uses `"links": {}`.
20. No field of another type: PASS — `version` has only the base fields plus `origins`, and `content` is `{}`.

## Failures to fix
None.
