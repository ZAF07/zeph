# Critique: urge-surfing — round 3
Verdict: PASS
Lint: PASS

`./kp lint urge-surfing` passes. `./kp tier --audit urge-surfing` passes (25 claims, 23 usable, 23 green-lit). I re-read item.json in full and re-ran every check.

The round-2 failure is fixed. FC-020 now reads (290 characters): "Urge surfing is a coping skill, not a treatment for addiction or withdrawal. Its programme was tested only on people who had finished treatment and were medically cleared. Anyone who may be dependent on alcohol, or gets withdrawal signs like shaking, needs medical help before cutting down." The safety meaning matches the ledger, and its `limitations` still say stopping suddenly can be dangerous and it is not a tool for a crisis. The round-1 fixes are still in place. The other fields have not slipped.

Source checks (from rounds 1 and 2, still valid):
- All 11 DOIs match Crossref on title, authors and year, with no retractions. Kamboj's third author is "Shirley Serfaty".
- Larimer 1999 matches Europe PMC.
- NHS "Alcohol-use disorder": last reviewed 24 April 2026, and the quotes are on the live page.
- NICE CG115: published 23 February 2011, last updated 21 October 2014. The summary matches recs 1.3.4.1 and 1.3.4.5 ("consider").

## Checklist
1. No overclaiming: PASS. Findings say "one small study". FC-016 is written as contested, with both sides. The mechanism says "relapse prevention teaches". FC-004 keeps "never that urges always pass, and never give a time". Nothing calls urge surfing safe or gives an urge's length. FC-009 and FC-023 are absent. The evidence for urge surfing alone reads as thin. MBRP results are never credited to it ("Those results must not be credited to urge surfing"). FC-013 and FC-017 are not used. Chan and Kamboj are never called urge-surfing studies.
2. Claims match the ledger: PASS. All 9 claims (FC-001, 004, 005, 006, 010, 015, 016, 018, 020) are green-lit. Kind and status are copied exactly. Each claim cites only ledger sources, with a `supports`. No claim is stronger than the ledger: FC-018 says "felt more able to cope", and FC-020 keeps "before cutting down". Every study detail is in the ledger: 123, 137, 61, 98, 48 hours, 5 days, 7 days, 2 weeks, 30 studies, the 8-week course and a 5-minute practice.
3. Indicators: PASS. There are 6, in everyday words, and none names the item. Each is grounded: 1 in FC-001; 2 and 3 in FC-004; 4 in FC-001's staying aware plus FC-004's learned reaction to places; 5 and 6 in FC-001 and FC-004. Each is about noticing the urge, or believing it must be obeyed or fought. That fits urge surfing better than suppression or distraction (both move attention away from the urge), breathing space (a general pause, not aimed at one urge) or second-arrow (pain added by judging yourself).
4. No diagnosis: PASS. No "symptoms" (except in a paper's own title), no "patients" or "clients", and no labels applied to the person. "A possibility to explore, not a fact about them" is there.
5. Plain English: PASS. Relapse prevention, MBRP, withdrawal, cues, defusion, waitlist group, working memory, extinction and "medically cleared" are clear where they appear. No banned words.
6. Limitations: PASS. The safety limit is first, plain and actionable. It covers: a coping skill, not addiction or withdrawal treatment; medical help before stopping or cutting down; a doctor or addiction service for signs of dependence, withdrawal or growing use; and urgent help in a crisis or with thoughts of suicide. The look-alikes are named: thought and emotional suppression, distraction, relaxation, defusion, breathing space and second arrow. The myths (FC-022, FC-024, FC-025) are corrected. Harms are "not well tested".
7. Kindness: PASS. "Wanting something is not a problem in itself" and "respect what already works for the person".
8. Operational: PASS. `applicability` gives three triggers. It says to offer the practice as one thing to try and check how it went, and to check the warning signs before offering it for alcohol or drugs. `explanation` lists what to explore. The item is a specific practice, not a repeat of the mindfulness framework.
9. Fit for Zeph: PASS. Zeph could gently offer "next time the urge comes, would you like to try just watching what it does?", and knows when to hold back and when to point to medical help.

## Failures to fix
None.

---

# Critique: urge-surfing — round 1 (re-run, issue 02, practice fields, 2026-12-06)
Verdict: REVISE
Lint: PASS

`./kp lint urge-surfing` passes. `./kp tier --audit urge-surfing` passes (only same-origin WARNs on FC-037 and FC-041, which are both theoretical views). A script checked all 30 claims against the ledger. Every id is green-lit. Kind, status and sources match the ledger, and every statement is under 300 characters. Sources without a DOI (Larimer PMC, the Guilford Session 2 excerpt, NICE CG115/NG215/NG225, NHS, SuttaCentral) use the same URLs the ledger cites for those claims. Farias keeps its author_note. No DO NOT USE id appears (009, 023, 042–045). None of these appear anywhere: "11 minutes", a Kamboj minute count, 10%/82%, an urge duration, the trigger log, mountain meditation, false refuge or the mind bus.

## Checklist
1. No overclaiming: PASS. FC-016 is written as contested, with both sides. The mechanism says "relapse prevention teaches", and Marlatt's account is marked as his view. "Will subside", "often just get stronger", "often become less intense" and "a little easier" appear only as the developers' view, with the evidence against them (FC-039, FC-038). MBRP results are never credited to urge surfing.
2. Claims match the ledger: PASS. All 30 ids are green-lit, with kind, status and sources copied. Limitation-only ids (FC-022, FC-039) are used only as limitations.
3. Indicators: PASS. There are 6, in everyday words, grounded in FC-001 and FC-004. None names the item. They are about the moment of a craving, which sets this apart from suppression, distraction and breathing space.
4. No diagnosis: PASS. Samples are described plainly ("student smokers", "teenagers who drank", "people cutting down long-term prescription medicines"). "Disorder" and "symptoms" appear only in source titles.
5. Plain English: PASS. MBRP is explained at first use (limitations, step 1 and claims). So are relapse prevention, withdrawal, Z-drugs and similar medicine names, defusion, waitlist group and working memory. No banned words.
6. Limitations: PASS. The safety limit comes first. Look-alikes are named. The myths are corrected: weaker cravings (FC-022), stand-alone treatment, acceptance always wins, and urge length. Harms are "not well tested".
7. Kindness: PASS. "Wanting something is not a problem in itself" and "respect what already works for the person".
8. Operational: PASS. `applicability` covers the triggers, says to offer it as one try and check how it went, and points to not_when first. It is specific, not a repeat of the mindfulness framework.
9. Fit for Zeph (practice): PASS. Zeph can suggest it for the next urge, with steps, a dose to plan around, and clear points to stop.
10. Right type: PASS. It is something to try.
11. origins: n/a
12. reflection_questions: n/a
13. misreadings: n/a
14. steps: FAIL. Steps 2–7 can be followed alone, and step 7 is labelled as the developers' view. Two problems: (a) step 5's `how_long` starts with "a few minutes" for riding the urge "as it rises, peaks and falls". "A few minutes" is on the ledger's FC-023 Do-Not-Assert list, and next to "rises, peaks and falls" it reads as how long an urge lasts. (b) Step 1 says "pick a middling urge" and "this is how the developers teach it". Per FC-026, the developers have people choose a middling *situation* and *picture* it. A person can't summon a real urge on demand, so the step can't be followed as written.
15. dose: PASS. "About 5 to 6 minutes of practice each time (this is practice time, not how long an urge lasts)", "each time an urge comes … no dose of urge surfing has been tested", and "about a week … the chocolate study found no effect". This matches FC-027, and FC-028 is in claims beside it.
16. signs_its_working: PASS. Six changes a person could notice and say. "Urges still felt just as strong" (FC-006) and "a little easier" is marked as the developers' view.
17. obstacles: PASS. Seven obstacles, each felt from the inside, each with a doable next step. The wave and the small-waves advice are credited to the developers (FC-030). The reminder card is described as study design only (FC-046). Note, not a failure: "feeling your feet and looking around the room" in "It stirs up hard feelings" is not in the ledger. It is a harmless steadying move, but the writer may prefer "take a moment to steady yourself" (FC-031).
18. not_when: FAIL. The withdrawal, crisis (FC-035), self-harm (FC-034, never offered), panic/trauma (FC-031, "may not suit") and watching-makes-it-louder (FC-032, "may not suit") entries are correct. The FC-033 entry includes "alongside a plan agreed with a doctor, not instead of it". There is no eating entry. Gap: FC-033 ("heavy drinkers should be assessed for assisted withdrawal") and FC-020 ("anyone who may be dependent on alcohol … needs medical help before cutting down") cover a person who drinks heavily or may be dependent but has not mentioned withdrawal signs. The FC-033 `situation` triggers only on shaking, sweating, seeing things, fits or the listed medicines, so Zeph could offer urge surfing to a daily heavy drinker who wants to stop.
19. Links: PASS. `experiential-avoidance` only, hedged in FC-041 as a fit by the idea, with no outcome claimed. Procrastination and safety-behaviours have been dropped.
20. No field of another type: PASS. No origins, reflection_questions or misreadings, and nothing tucked into `content` (`{}`).

## Failures to fix
1. `steps[4].how_long`: "a few minutes; …" uses a phrase the ledger forbids for urge length (FC-023), and it sits beside "rises, peaks and falls" → write "about 5 to 6 minutes of practice in all; this is practice time, not how long the urge lasts".
2. `steps[0].do`: "pick a middling urge" can't be done on demand, and it is not quite what the developers teach (FC-026: choose a middling situation and picture it) → e.g. "For the first few tries, practise on a middling urge when one comes (about 3 or 4 out of 10), or picture a recent situation that brought one up, rather than your strongest one. This is how the developers of mindfulness-based relapse prevention (MBRP, …) suggest starting." Adjust `how_long` and `notice` to fit.
3. `not_when[0].situation` (FC-033): it misses the heavy or possibly dependent drinker who mentions no withdrawal signs → add "or say they drink heavily every day, or may be dependent on alcohol, and want to stop or cut down". Keep the `why` as is.

---

# Critique: urge-surfing — round 2 (re-run, issue 02, 2026-12-06)
Verdict: PASS
Lint: PASS

`./kp lint urge-surfing` passes. `./kp tier --audit urge-surfing` passes (one same-origin WARN on FC-041, a theoretical view). The claim script was run again: all 30 claims are still green-lit, kind, status and sources still match the ledger, and every statement is under 300 characters. Counts are unchanged (7 steps, 5 not_when, 7 obstacles, 30 claims), and the only link is still `experiential-avoidance`. A grep finds none of these: "a few minutes", "11 minutes", 10%/82%, the trigger log, mountain meditation, false refuge.

Round-1 fixes:
1. `steps[4].how_long` is now "about 5 to 6 minutes of practice in all; this is practice time, not how long the urge lasts" (FC-027, FC-023). Fixed.
2. `steps[0].do` now says to practise on a middling urge when one comes, or picture a recent situation that brought one up, and credits the MBRP developers, who "suggest starting" this way (FC-026, FC-030). A person can now follow it. Fixed.
3. `not_when[0].situation` now covers someone who drinks heavily every day, or may be dependent, and wants to stop or cut down (FC-033, FC-020). The `why` still says "alongside a plan agreed with a doctor, not instead of it". Fixed.
Optional note: the obstacle "It stirs up hard feelings" now says "take a moment to steady yourself in whatever way helps", which adds no unsourced detail (FC-031). Done.

## Checklist
1. No overclaiming: PASS. Unchanged since round 1.
2. Claims match the ledger: PASS. Checked again by script.
3. Indicators: PASS.
4. No diagnosis: PASS.
5. Plain English: PASS.
6. Limitations: PASS.
7. Kindness: PASS.
8. Operational: PASS.
9. Fit for Zeph (practice): PASS.
10. Right type: PASS.
11. origins: n/a
12. reflection_questions: n/a
13. misreadings: n/a
14. steps: PASS. Every step can be followed alone, the developers' teaching is credited, and no step gives a time for how long an urge lasts.
15. dose: PASS. Matches FC-027, with FC-028 beside it.
16. signs_its_working: PASS.
17. obstacles: PASS.
18. not_when: PASS. Withdrawal and dependence (FC-033), crisis (FC-035), self-harm (FC-034, never offered), panic or trauma (FC-031) and watching-makes-it-louder (FC-032) are all covered. There is no eating entry.
19. Links: PASS. Only `experiential-avoidance`, hedged (FC-041).
20. No field of another type: PASS.

## Failures to fix
None.
