# Critique: body-scan — round 2
Verdict: PASS
Lint: PASS

All 7 round-1 failures are fixed. `./kp lint body-scan` passes, with the expected WARN that Ussher 2014 differs from Crossref's 2012. `./kp tier --audit body-scan` passes (23 claims, 23 usable, 23 green-lit). Its only WARN is for ggia.berkeley.edu, which the item does not cite. I re-read item.json in full and re-ran every check. I compared all 17 sources with Crossref by script: every author list and every title matches exactly.

How each round-1 failure was fixed:
1. Authors: dreeben (Michelle H. Mamberg), gan (Ruochen, Liuyi, Shulin), aras (all six names), canby (Adrian A. Lopez, Roberta E. Goldman), colgan (Paul Michael), kelly-garland (Amber Kelly) and johles (Lis) now match Crossref.
2. The bedtime indicator now reads "lie awake with a busy mind and want something slow to do in bed, longer than a few breaths, that doesn't ask them to make themselves relax". The tense body is gone. The relax-on-command clause sets it apart from progressive muscle relaxation (PMR), and "longer than a few breaths" sets it apart from breathing-space.
3. The 10–20 minute home-practice indicator is removed. 5 indicators remain.
4. The pain indicator now ends "wants something to do with the sensation, not just a new way to think about it". That sets it apart from second-arrow, and it adds no pain-relief wording.
5. Applicability 2 now says four things. The eased distress showed only in the clinic, not at home, so Zeph promises nothing. Keep it short and optional. Stop or turn attention outward if focusing on the pain makes it feel more alarming. It does not replace the person's own pain care.
6. Limitation 1 now links lasting bad effects only with "feeling flooded or on edge, and with feeling numb or far away". Painful memories stay as a reason to stop.
7. "Post-traumatic stress" is explained in limitation 2 and in FC-017 ("lasting distress after a frightening event"). The gan-2022 summary says "no-practice comparison groups" and "results that varied a lot". The britton-2021 summary says "feeling flooded or on edge".

The Ussher year (2014) stays correct. It is the print issue year (37(1), February 2014), the same rule the ledger uses for Anālayo in FC-003. The online date 2012-11-06 is recorded in metadata.

## Checklist
1. No overclaiming: PASS. FC-005 and the mechanism are "one idea… not a proven cause", in the clinic only, with pain severity unchanged. FC-007 and limitation 3 make the practice alone read as thin. No MBSR or MBCT course result is credited to it. Nothing says it reduces pain or fixes sleep (applicability 3: "never as a sleep treatment"). FC-017 is written as contested, giving both sides. Limitation 1 now matches FC-018. The Do-Not-Assert list is respected.
2. Claims match the ledger: PASS. All 8 claims (FC-001, 004, 013, 005, 007, 011, 014, 017, 018) are green-lit, and `type` and `epistemic_status` are copied correctly. Each claim cites only sources the ledger lists for it, each with a `supports`. No statement is stronger than its ledger entry. The shortened FC-017 (297 characters) keeps both sides and the "mindfulness groups" result. Every study number in the item is in the ledger. All sources match Crossref.
3. Indicators: PASS. There are 5, in everyday words, and none uses jargon. Grounding: 1 in FC-001/FC-006; 2 in FC-005/FC-009; 3 in FC-012/FC-004/FC-013; 4 in FC-013/FC-021; 5 in FC-021. Indicator 5 names the practice only as something the person mentions, which is accepted for practices (as in breathing-space). How they tell it apart:
   - From PMR: 3 and 4 are about not being asked to relax on command.
   - From breathing-space: 3 asks for something "longer than a few breaths", and 1 is a lasting disconnection from the body, not tightening in a stressful moment.
   - From affect labelling: none is about naming a feeling.
   - From second-arrow: 2 now asks for something to *do* with the sensation.
4. No diagnosis: PASS. No labels on the person. "Symptoms" and "patients" appear only in source titles.
5. Plain English: PASS. MBSR, MBCT, meta-analysis, randomised trials, dissociation and post-traumatic stress are each explained where they appear. No banned words.
6. Limitations: PASS. There are 8. The look-alikes are named: PMR, breathing space, affect labelling, yoga nidra and guided imagery. All three myths are corrected. Small, student-heavy samples are noted.
7. Kindness: PASS. It is always an invitation, with choices about whether, how long, and lying or sitting. The "Let it be" component says relaxation may come or not, "either way the practice is working as meant".
8. Operational: PASS. Applicability gives five clear triggers, with care specific to pain and to bedtime. Limitation 1 is a stop rule Zeph can act on: signs, then open the eyes, move, or turn to outside sounds. Limitation 2 says what to do after trauma. Limitation 4 says what to do with health worry. The item is narrower than the mindfulness framework.
9. Fit for Zeph: PASS. Zeph could offer "would you like to try slowly noticing what's there in your body, without trying to change it?" and knows when to hold back and when to stop.

Note (not a failure): the kelly-garland evidence summaries say "high arousal" and "too much arousal". A later edit could say "feeling keyed up or on edge".

## Failures to fix
None.

---

# Critique: body-scan — re-run (issue 02), round 1 — 2026-12-06
Verdict: REVISE
Lint: PASS (one WARN: Ussher 2014 year differs from Crossref's 2012, the online-first date; expected)

## Checklist
1. No overclaiming: PASS — mechanism is "one idea" (FC-005, emerging) and MBSR/MBCT's view (FC-035, theoretical); no "causes"; FC-017 is written as contested in the claim, limitations and not_when; sleep, stress, pain and avoidance are never claimed as effects.
2. Claims match the ledger: PASS — all 25 claim ids are green-lit; type and epistemic_status copy the ledger (Myth FC-021 as limitation/supported); each claim cites only sources the ledger lists for it; none is stronger than its ledger line (FC-004 and FC-033 are trimmed, not widened). The NHS handout (T3) never stands alone: FC-024, FC-027, FC-029 and FC-035 each also cite T1 sources.
3. Indicators: PASS — 6, in everyday words, grounded (FC-001/FC-006; FC-005/FC-009; FC-012/FC-031; FC-013/FC-021; FC-021; FC-035); "longer than a few breaths" and "can't make their body relax on command" separate it from the breathing space and progressive muscle relaxation.
4. No diagnosis: FAIL — claim FC-030 statement says "some said their symptoms had not changed". Everything else avoids labels (crisis entry says "hearing or seeing things others don't"; "insomnia" appears only in a suggestion to see a doctor).
5. Plain English: FAIL — "MBCT" is used unexplained in `mechanism` ("As MBSR and MBCT teach it") and `applicability` bullet 3 ("the MBCT version"); it is first explained only in `limitations` 3. All other terms are explained (MBSR, dissociation, post-traumatic stress, experiential avoidance, CBT for insomnia). No banned words.
6. Limitations: PASS — 9; look-alikes named (progressive muscle relaxation, breathing space, affect labelling, yoga nidra, guided imagery); the three ledger Myths (FC-021, FC-022, FC-023) corrected as "A common belief is…"; Anālayo's history worded as his reading.
7. Kindness: PASS — invitation-only framing, nothing blames; dozing, wandering and feeling nothing are "not a failure".
8. Operational: PASS — applicability says when and how to offer it; limitations say what not to assume (no sleep, pain or avoidance claims; trauma contested; health worry untested); narrower than the mindfulness framework.
9. Fit for Zeph (practice): PASS — clear steps, dose, choice and stopping points; Zeph can suggest it as something to try.
10. Right type: PASS — practice.
11. origins: n/a
12. reflection_questions: n/a
13. misreadings: n/a
14. steps: PASS — 8 steps followable with no other source; every timing marked "a rough guide, not a timing from a study"; left-then-right order not called correct; no "breathe into" or "release" (handout lines the ledger dropped); stop/move-on step rests on FC-018/FC-037.
15. dose: PASS — worded as the trials' use (about 18 to 20 minutes, once a day, 2 to 8 weeks) with "no everyday dose has been tested" and "no bigger than with guided imagery", matching FC-025; the 45-minute course version (FC-026) is not used and the 10-minute single go (FC-009) is not a dose.
16. signs_its_working: PASS — 7 things a person could say; first carries "as some people who tried it describe"; FC-030 signs (less jumpy, reacting differently to discomfort that stays, pausing before snapping, more aware of breathing and posture); sleep sign is "If sleep was their reason…" only; no headache sign (FC-038).
17. obstacles: PASS — 7, felt from the inside, each with a concrete next step; falling-asleep fix from FC-029 not called tested; no "more awake time of day"; no survey figure given as a rate.
18. not_when: PASS — 6 entries Zeph can see in a chat, each with what to do instead, each on a green-lit limitation (FC-018, FC-033, FC-037, FC-019, FC-036, FC-037). Crisis goes to the safety path and says "may not suit right now"; trauma entry never says "harmful" and does not offer eyes open as a trauma fix; health-worry entry has no doctor line (owner's decision); FC-017 veterans result never presented as beating other practices.
19. Links: PASS — `experiential-avoidance`, hedged as fit by design only (applicability 5, limitations 5) on FC-035/FC-005 with FC-034; no rumination link.
20. No field of another type: PASS — no origins, reflection_questions or misreadings; content is {}; no spin-offs (no non-striving concept, mindful movement or sleep body scan); no Lindahl figures; no "spiritual bypass".

## Failures to fix
1. claims → FC-030 `statement`: "some said their symptoms had not changed but how they responded had" uses "symptoms" → write "some said what troubled them had not changed but how they responded to it had" (same meaning, under 300 characters).
2. version.mechanism and version.applicability[2]: "MBCT" unexplained → explain on first use in each field, e.g. "MBCT (Mindfulness-Based Cognitive Therapy, an 8-week course that adds ideas from cognitive therapy)", or "the version used in MBCT, a related 8-week course".
