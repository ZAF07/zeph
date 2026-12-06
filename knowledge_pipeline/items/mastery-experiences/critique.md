# Critique: mastery-experiences — round 1 (2026-12-06)
Verdict: REVISE
Lint: PASS

Scripted check (scratchpad): all 48 claim ids are green-lit; every `type` and `epistemic_status` matches the ledger; every evidence source (including the records copied from approved items: richards-2016, dahne-2019, cuijpers-2026, dimidjian-2006, abramson-1978, furukawa-2018) is listed in THIS ledger for that claim; every claim has a `supports`; all statements and excerpts are under 300 characters; no source is unused. FC-030, FC-031 and FC-044 are absent. Framework block matches (lint).

## Checklist
1. No overclaiming: FAIL — `mechanism` says "repeated lack of control teaches giving up". That is the old theory, and FC-006 (Maier & Seligman 2016) says the opposite: giving up is the unlearned default, and what is learned is control. Step 8's "Partly tested in the lab" also covers the step growing "a little bigger", which no lab study tested and Ashford (FC-024) cuts against. Everything else holds: the not-known points are stated everywhere (definition, explanation, applicability, limitations 1–3, 6), "small wins reverse helplessness" never appears, and FC-020 is written as contested.
2. Claims match the ledger: FAIL — FC-039 says self-guided BA "helps less on average than when it's done with support". The ledger compares it with BA overall (SMD 0.36 vs 0.67), not with supported BA. All other claims keep the ledger's meaning and are no stronger. Parker 2022 is right (37-person pilot, 18 minutes, measured straight after, no p-values). Klein & Seligman is "later papers report". Bandura & Schunk has no numbers. James has no percentages and names no group.
3. Indicators: PASS — 7 everyday signs in what people say or do, grounded in FC-003 (Pearlin items), FC-005/019/022 (waving off wins), FC-007 (one setback spreads) and FC-008 (too big). None names the item. The waved-off win and "nothing I do makes any difference" set this apart from behavioural activation's low-mood and dropped-activity signs.
4. No diagnosis: PASS — "depression" and "MDD" appear only inside source excerpts; the text says "low mood". No parent-blaming.
5. Plain English: FAIL — "inpatients" (limitation 4, claims FC-016 and FC-020) and "meta-analysis" (claims FC-010 and FC-011) are not explained. No banned words.
6. Limitations: PASS — 12 limitations. Look-alikes are named (BA, behavioural experiments, pep talk, explaining-style and hope programmes). Both myths (FC-045, FC-046) and the soft myth (FC-010, "It can sound like…") are corrected. The counter-evidence is all there: Dweck, Furukawa, Kube with the Houben failed repeat, and Ashford.
7. Kindness: PASS — flops are put down to "the step, the timing or the strategy", never to effort. The real-lack-of-control `not_when` says "could add blame".
8. Operational: PASS — applicability gives the moments to use it. The explanation gives four things to explore. The limitations say what Zeph must not promise or assume. The overlap with dichotomy-of-control is noted, not repeated, and step 1 stays on "what is yours".
9. Fit for Zeph (practice): PASS — Zeph can suggest it as something to try, with clear, labelled steps.
10. Right type: PASS — a practice.
11. origins: n/a
12. reflection_questions: n/a
13. misreadings: n/a
14. steps: FAIL — every step can be followed without looking anything up, and most labels match FC-043. Two do not. Step 8: the lab support (FC-013) is for mixed success only, but the label "Partly tested in the lab" also covers "a little bigger", which is graded mastery and carries the FC-024 caution. Step 2: "Close to what was tested" stretches a single study of children learning maths (FC-012) and gives no Ashford caution next to it. Step 6 is right: writing progress is tested (FC-026), "your part" is lab only (FC-016), and it is flagged as the least tested step.
15. dose: PASS — opens "No dose has been tested". Every number is marked as a suggestion, and the nearby-studies list matches FC-042. Not attributed to any study.
16. signs_its_working: PASS — 6 changes the person could notice and say.
17. obstacles: PASS with one fix (see failure 5) — each `feels_like` is from the inside and each `way_through` is something to do. "That doesn't count" promises no fix (FC-020). The lute obstacle is labelled as a parallel. But "It all feels too big" uses Weick's view and the Epictetus line for a personal problem without calling them parallels (FC-008 notes; FC-050 is about character).
18. not_when: PASS — all six ledger safety points are covered: FC-038 (crisis, safety path), FC-033 ("may not suit and could add blame"), FC-034, FC-039, FC-037 and FC-036, each worded "may not suit" or "may not be enough". Each `fact_check_id` is a green-lit limitation claim.
19. Links: PASS — `targets: ["learned-helplessness"]` is the owner's hedged link. It is carried by FC-013/014/015/016, with FC-040, FC-041 and FC-021 in limitations 1–3 and the explanation. All four Green-Light conditions are met: the noticing step is marked lab-only, the evidence is described as lab studies plus one hospital study, nothing is promised, and the real-lack-of-control `not_when` is kept.
20. No field of another type: PASS — `content` is `{}`. No spin-off material (attribution retraining, hope mapping, progress principle) has been moved in.

## Failures to fix
1. `version.mechanism`: "Helplessness researchers think repeated lack of control teaches giving up and that seeing your actions work can undo it" goes against FC-006. → Use something like: "On Maier and Seligman's view, from rat studies, giving up is the brain's default response to long stress you can't control, and noticing that you do have control can switch it off; they only speculate that this applies to people."
2. `version.steps[7]` (step 8): the label "Partly tested in the lab" covers the "a little bigger" growth, which is untested, and Ashford (FC-024) found graded mastery went with lower self-belief. → Label the growth as a suggestion, and say keeping the same size is fine. Something like: "A suggestion, not tested: make the next step a little bigger only if it feels doable; making tasks harder step by step didn't reliably build self-belief in exercise programmes." Keep "in one lab study, success mixed with some failure…" for the flop part only.
3. `version.steps[1]` (step 2): "Close to what was tested" overstates one study of children learning maths. → Start with "Tested only in one study of children learning maths: …", so the label matches FC-012.
4. `claims` FC-039 `statement`: "than when it's done with support" changes the ledger's comparison. → Use "helps less on average than behavioural activation overall".
5. `version.obstacles[2]` ("It all feels too big") `way_through`: Weick and Epictetus are used for a personal problem without a parallel label. → Add "(a parallel: Weick wrote about social problems, and Epictetus about growing character)", or similar.
6. Plain English: "inpatients" in `limitations[3]` and in claims FC-016 and FC-020, and "meta-analysis" in claims FC-010 and FC-011. → Use "people being treated in hospital" and "a study pooling many studies".

---

# Critique: mastery-experiences — round 2 (2026-12-06)
Verdict: PASS
Lint: PASS

Scripted check re-run: 48 claims, all green-lit; every kind and status matches the ledger; every evidence source is listed in this ledger for its claim; every claim has a supporting source; nothing is over 300 characters; no source is unused. The counts of steps, limitations, indicators, `not_when` (FC-038/033/034/039/037/036), obstacles and signs are the same as round 1. The dose still opens "No dose has been tested", and `targets` is unchanged. Nothing has regressed.

## Round 1 failures
1. `mechanism`: fixed. It is now Maier and Seligman's view, from rat studies: giving up is the unlearned default and control is what is learned. Use in people is only speculated (FC-006).
2. Step 8: fixed. Making the step bigger is now "A suggestion, not tested", with the Ashford caution (FC-024) and "keeping the same size is fine". The lab label covers mixed success only (FC-013).
3. Step 2: fixed. It now says "Tested only in one study of children learning maths" (FC-012).
4. FC-039: fixed. It now says "than behavioural activation overall", which matches the ledger.
5. "It all feels too big": fixed. Weick (social problems) and Epictetus (character) are labelled "parallels only".
6. Plain English: fixed. Statements now say "people being treated in hospital" and "a study pooling many studies". The new scope fields keep the ledger's meaning:
   - FC-016: hospital patients and students in short lab tasks.
   - FC-020: two hospital studies from one group.
   - FC-022: one large pooled study.
   - FC-027: one pooled study of 27 studies, many of them short lab studies.
   - FC-037: pooled correlational studies with small effects.
   FC-016's "strikingly" is now "did better", which is weaker than the ledger, so it is fine.

## Checklist
1–10: PASS. 11–13: n/a. 14–20: PASS. Round 1's reasons for each line still hold.

## Note (not a failure)
- Claim FC-043's `evidence_summary` for miller-norman-1981 still says "inpatients". It is a source summary, not a statement Zeph says, but it could become "people treated in hospital" for consistency.
