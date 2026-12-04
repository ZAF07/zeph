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
