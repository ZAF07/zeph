# Critique: cognitive-reappraisal — round 2
Verdict: PASS
Lint: PASS

All 7 round-1 failures are fixed:

- `mechanism` now hedges with "researchers argue" (FC-012) and "in one diary study" (FC-014).
- Limitation 4 now says "a larger, pre-planned repeat of a *related* daily-life study". It no longer implies Troy 2013 failed to replicate.
- FC-011 now says "being better at reappraising".
- FC-010 is dropped, leaving 11 claims. Its sources stay because other claims cite them: denny-ochsner-2014 under FC-003 and goldin-2012 under FC-017.
- FC-017 glosses CBT as "a common talking therapy". At 296 characters it is still under 300.
- "Symptoms" is gone from all three evidence summaries.

goldin-2012 under FC-017 is clean. Its summary reads "Confidence in reappraising rose during CBT and explained part of its effect". It names no disorder and gives no sample detail. "Social anxiety disorder" and "depressive symptoms" now appear only in the goldin-2012 and troy-2010 source titles, which must match Crossref. The 20 sources are unchanged since the round-1 Crossref check, so every title and author list still matches. I re-audited every field and found no new failures.

## Checklist
1. No overclaiming: PASS — the definition and mechanism use "in the main model researchers use" (FC-002). FC-004 is "one theory". The lab effect is "small-to-medium on average" (FC-007). The single-review and single-study points are now hedged. The controllability point is "may" and "contested", with both sides given in FC-011 and limitation 4. Nothing says reappraisal causes well-being (FC-008), and nothing says low reappraisal causes any condition. The Do-Not-Assert list is respected.
2. Claims match the ledger: PASS — there are 11 claims: FC-001, 002, 003, 004, 007, 008, 011, 012, 013, 014 and 017. All are green-lit. `type` and `epistemic_status` are copied correctly, and each claim cites only sources the ledger lists for it, each with `supports`. No claim is stronger than its ledger statement. Every study detail in a scope is in the ledger. Eleven claims is above the 4–7 target, but it is justified for a practice. Four definitions are needed to separate it from suppression and CBT restructuring. The others carry the look-alikes (FC-013) and the honest limits (FC-011, FC-012, FC-014).
3. Indicators: PASS — there are 6. Each is something a person says or does, in everyday words, with no jargon and without naming the item. Each is grounded: 1 in FC-001/FC-003; 2 in FC-003 (reality challenge); 3 in FC-003 (distancing); 4 in FC-002 and the FC-023 ERQ wording; 5 in FC-011, as a fit signal; 6 in FC-023/FC-012. Each fits this item better than emotional-suppression, whose signs are all about hiding a feeling already there. None of these six is about hiding.
4. No diagnosis: PASS — no labels on the person and no "symptoms" outside a source title. Limitation 8 says difficulty reappraising is never a hint of a condition. FC-009 stays out of the claims.
5. Plain English: PASS — CBT, meta-analysis, cross-sectional, preregistered, diary study, reconstrual and repurposing are each explained where they appear. There are no banned words. "Clients" appears only inside a source quote.
6. Limitations: PASS — there are 8. The look-alikes are named: suppression, distraction, rumination, distancing, arousal reappraisal and CBT restructuring. Myths FC-018, FC-019 and FC-020 are each corrected. The contested point, the questionnaire-versus-daily mismatch, culture, and the fact that chat-prompted use is untested are all covered.
7. Kindness: PASS — no blame. Limitation 1 says Zeph should never push a bright-side reading the person doesn't believe.
8. Operational: PASS — `applicability` gives four triggers, including checking how intense the feeling is. `explanation` lists what to explore with the person and says to build on what the person already does. `limitations` says what not to assume. The item is narrower than the framework.
9. Fit for Zeph: PASS — Zeph could offer one gentle "maybe the feeling is following one reading of what happened; is there another way it could look?". It also knows not to promise that this will help.

## Failures to fix
None.

---

# Critique: cognitive-reappraisal — round 1 (re-run as practice, issue 02, 2026-12-06)
Verdict: REVISE
Lint: PASS (`./kp lint cognitive-reappraisal`, Crossref check on; the first try hit a Crossref 429 and the retry passed)

Only one source field is wrong. Everything the owner decided is in place. The suppression link says only "a tested alternative to hiding a feeling in the moment" (limitation 9, FC-031), and says whether practice loosens the habit is contested (FC-030). The catastrophising link is hedged with FC-033, and FC-017 is covered by limitation 6. all-or-nothing-thinking is gone. FC-042 is nowhere in the item. No field gives minutes. Webb is never cited for reappraisal beating suppression: its evidence entries cover only the model split, the tactics, d = 0.36 overall and distraction. None of the spin-offs is built as its own item. Self-distancing (step 3) and temporal distancing (step 5) stay as steps, which the fact-check allows. Feel-heard-first appears only as the FC-039 not_when.

## Checklist
1. No overclaiming: PASS — `mechanism` opens "How it works is not settled". FC-004 is "one theory". The lab effect is "small-to-medium on average". FC-008 says the link is not causal. FC-011, FC-030 and FC-036 are each written as contested, with both sides. The catastrophising evidence is "may help, not a fix", with "few show the re-judging causes the improvement". Every point on the Do-Not-Assert list is respected.
2. Claims match the ledger: PASS — 30 claims, every id green-lit. A script check found `type` and `epistemic_status` match the ledger for all 30, and every evidence source is one the ledger lists for that claim, each with `supports`. No statement is stronger than its ledger line. Some leave out effect sizes, as the Do-Not-Assert list requires. All statements are under 300 characters, in plain words, with terms glossed (meta-analysis, cross-sectional, preregistered, diary study, CBT). FC-024 is worded as what the trial did. FC-025 says no daily-life dose has been tested against no practice. 30 claims is far above the 4–7 aim, but each one backs a step, sign, obstacle, not_when or link.
3. Indicators: PASS — there are 6. Each is something a person says or does, in everyday words, and none names the item. Each is grounded: FC-001/FC-003, FC-003 reality check, FC-027 replaying, FC-029/FC-023, FC-011 as a hedged fit signal, and FC-023. None is about hiding a feeling, so they stay apart from emotional-suppression.
4. No diagnosis: PASS — no labels or "symptoms" anywhere. FC-037 hides the clinical group ("22 patients in a clinical group") and tells Zeph never to hint at a condition. Limitation 8 repeats this. "Depression" appears only as a study measure inside FC-011's findings.
5. Plain English: PASS — no banned words. Every term is glossed. "Clients" appears only inside a source quote. "Patients" appears once, in FC-037's scope, describing a study sample, which is acceptable.
6. Limitations: PASS — there are 10. The look-alikes are named: suppression, distraction, rumination, arousal reappraisal and CBT restructuring. The myths in FC-018, FC-019 and FC-020 are each corrected. The limits of the evidence (lab tasks, questionnaires, culture, untested in AI chat) are stated.
7. Kindness: PASS — no blame. "Never push a bright-side reading the person doesn't believe". In step 7, "a small change or none at all is fine". The FC-034 not_when warns against making the person feel their reaction is the problem.
8. Operational: PASS — `applicability` gives four triggers, including checking how strong the feeling is. `explanation` lists what to explore and says to build on what the person already does. `limitations` says what not to assume. The item is narrower than the framework.
9. Fit for Zeph (practice): PASS — Zeph could suggest it as something to try, with clear steps, an honest dose and clear stop points.
10. Right type: PASS — the item is something a person does, so `practice` is right.
11. origins: n/a
12. reflection_questions: n/a
13. misreadings: n/a
14. steps: PASS — there are 8. A newcomer can follow each one without looking anything up. Each says what to do, how long and what to notice. "Fly on the wall" is explained in the step. Steps 3–5 are offered as alternatives ("Pick one way… Or… Or…"), and step 6 ties them together. Step 8 is hedged ("might still be changed", "only if it fits"), as the fact-check's synthesis note asks. The step times give no minutes, which fits FC-042.
15. dose: PASS — it rests on FC-024, a `finding`. It is worded as what the trial used: about three times a day, for three weeks, in mostly female students, with prompting only in weeks 1 and 3 doing about as well. It adds that no daily-life dose has been tested against doing no practice (FC-025). `how_long` says the trial did not report minutes and gives none. That matches the ledger and the owner's decision, so the missing minutes are not a failure.
16. signs_its_working: PASS — there are 6, each worded "may" and each something a person could say. They are grounded in FC-041, FC-027, FC-028, FC-023 and FC-026 (the last limited to "if they use the step-back way"). None says "hides feelings less" or "feels less raw".
17. obstacles: PASS — there are 6. Each `feels_like` is from the inside, and each `way_through` is a concrete action. "Hard at first" says it "got easier … for some people", as the fact-check correction asks, and pairs "keep going" with "try a smaller upset". "Nothing to reframe" rests on FC-035's lack-of-resources finding. Glossing that as "no money or no time" is a fair everyday reading.
18. not_when: PASS — there are 7, covering every safety limitation the ledger lists: FC-034, FC-011, FC-035, FC-037, FC-043, FC-039 and FC-040. Each is a `limitation` claim of this item. Each situation is something Zeph can see in a chat, and each `why` says what to do instead. The crisis entry sends Zeph to its safety path. Harms are worded "may not suit" or "could", never "proven to harm". The FC-011 entry gives both sides. The FC-037 entry suggests a professional and names no condition.
19. Links: PASS — `targets` lists emotional-suppression and catastrophising. Both exist (lint), and the fact-check keeps both, hedged. Limitations 9 and 10 say why each fits and how far the fit goes.
20. No field of another type: PASS — no origins, reflection_questions or misreadings, and `content` is `{}`.

## Source notes asked about
- butler-2003, "Frank H. Wilhelm": not a problem. `metadata.author_note` is how lint's author check accepts a deliberate difference from Crossref (`crossref.py` reads it). The note gives the reason, and Wilhelm matches troy-2010 and the published paper.
- foroughi-2021: a problem, a small one (failure 1). The URL can stay as the PMC link. But with `doi: null`, lint skips the Crossref check for this source, because it only checks the top-level `doi`. Item-craft says `doi` is the bare DOI. I checked Crossref: 10.47626/2237-6089-2018-0106 is real, and its title and four authors match the item. `./kp tier` now puts the prefix in T1. The ledger's note dates from before 10.47626 was in the tier map. Another item already sets a DOI with a PMC URL (social-comparison veleda-2024).

## Failures to fix
1. `sources[foroughi-2021]`: `doi` is null and the DOI sits only in `metadata.doi`, so the Crossref check never runs on this source → set `"doi": "10.47626/2237-6089-2018-0106"`, keep the PMC `url`, remove `metadata.doi`, and re-run lint.

Optional, not failures: limitation 10 could add that the catastrophising-related studies were guided by a therapist or experimenter (FC-032 scope). The FC-035 claim statement could keep its "lack of resources" clause, so the "Nothing to reframe" obstacle's basis appears in the item itself.
