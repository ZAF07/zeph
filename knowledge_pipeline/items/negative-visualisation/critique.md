# Critique: negative-visualisation — round 2
Verdict: PASS
Lint: PASS

All 9 round-1 failures are fixed. I re-read item.json in full and re-ran every check. Lint: `negative-visualisation: PASS`.

Round-1 fixes, checked:
1. There are now 11 claims, 5 of them limitations. FC-003 and FC-019 are gone, along with their sources (Irvine 2008 and the Pohlenz Latin text). No source left in the list is unused: Chouinard, Peabody's Cicero and Seneca's Letter 13 are still cited by FC-001, FC-005 and FC-015. The FC-019 myth correction stays in version limitation 5, and the Latin names stay in `aliases`.
2. FC-008 now says "People asked to predict the result did not expect this", which matches the ledger's "did not expect it". The scope says "a later small study of 62 Japanese college students partly agreed". "62 Japanese college students" is in the ledger: FC-008's Hatori source line says "Japanese college students (N = 62)" and FC-009 says "a small Japanese study (62 college students)". The Koo evidence summary no longer says "forecasters".
3. FC-012 now says "an imagined pleasant experience" and keeps both halves of the real-day study (296 characters). Limitation 2 now says "in one real-day study, for students already content with life", so the "especially" overreach is gone.
4. FC-005 credits the suddenness argument to Cicero and Seneca only. Epictetus gets his Ench. 3 point: if you keep in mind what a thing is, its loss will not disturb you (294 characters). This is faithful to the ledger.
5. `definition` no longer says the ancient practice is brief. "As Zeph offers it, short" makes brevity Zeph's guidance, not a claim about the ancient texts.
6. Indicator 3 now has "some time ago" and "now that it no longer feels raw". Applicability 2 adds "only if the loss no longer feels raw" and "not a promise that it will soften a future loss".
7. Indicator 2 now ends "wonders how much they would miss it if it were gone". That ties it to Marcus 7.27 (FC-006) and sets it apart from gratitude practice and savouring.
8. Limitation 1 now spells out "anxious" as "seeming anxious or on edge right now, or saying they worry a lot". It keeps every Do-Not-Assert exclusion (grieving, caring for someone who is dying, anxious, "what if" thinking) and adds "expecting a real loss soon".
9. FC-013's evidence summary now says "scores that may have drifted back towards average on their own".

The new look-alike lines are faithful to the ledger:
- **Defensive pessimism** is "setting low expectations before a risky performance so anxiety helps rather than overwhelms; that aims at performance, not appreciation". That matches FC-017, and it does not include the "thinking through what could go wrong" wording the ledger dropped.
- **"Stiff upper lip" stoicism** is "keeping feelings in and going it alone, which researchers link to delayed help-seeking". That is a fair plain-words version of FC-021's domains and copies its hedge ("link", not "cause").

Source records are unchanged from round 1, where I checked every DOI against Crossref and every edition, translator, year and locator against the cited pages. All matched.

## Checklist
1. No overclaiming: PASS.
   - The ancient reasons are always attributed: "The Stoics argued", "Cicero and Seneca argued", "Marcus Aurelius and Seneca urged".
   - The modern work appears only as "related exercises suggest" or "a related exercise, not the Stoic practice".
   - "Neither reason has been tested directly" is in `mechanism`.
   - FC-005 is never stated as fact. Limitation 6 and applicability 2 both rule that out.
   - Nothing says "causes". FC-014's scope says "links, not proof of cause".
2. Claims match the ledger: PASS. All 11 ids are green-lit (FC-001, 002, 005, 006, 007, 008, 012, 013, 014, 015, 018). `type` and `epistemic_status` are copied exactly, and each claim cites only sources the ledger lists for it, all marked `supports`. The shortened FC-008 and FC-012 keep the ledger's meaning. Every study detail is in the ledger:
   - University of Virginia; relationships of at least 5 years with satisfaction at or above average; 62 Japanese college students
   - two universities in China; 45 high worriers around Birkbeck, London; 222 caregivers of people with dementia
3. Indicators: PASS. There are 5. Each is something a person says, in everyday words, and none names the item or uses jargon. Each is grounded in a claim:
   - 1: FC-006 and FC-008
   - 2: FC-006 (Marcus 7.27)
   - 3: FC-005 and FC-001
   - 4: FC-006 and FC-007
   - 5: FC-001

   Each fits this item better than its look-alikes. Indicators 1 and 2 carry the loss contrast that gratitude practice and savouring lack. Indicators 3 and 4 are calm and reflective, not the hard-to-stop "what if" of worry or catastrophising.
4. No diagnosis: PASS. There are no clinical labels on the person and no "symptoms". "Patients" appears only in the Hebert source title.
5. Plain English: PASS. None of the banned words. Rumination, catastrophising, defensive pessimism and drifting scores are each explained in the same sentence. "Affective" and "positive affect" appear only in source titles and a quote.
6. Limitations: PASS. There are 6. They cover when not to offer it, the backfire risk, look-alikes (gratitude, savouring, worry or catastrophising, defensive pessimism, everyday stoicism) and the three myths, each corrected.
7. Kindness: PASS. The tone is warm, with nothing judging. The stark Epictetus example comes with "put it gently".
8. Operational: PASS. `applicability` says when to use it ("fairly steady", a loss that is "no longer raw") and how ("offer it gently… check how it lands… drop it"). `explanation` gives questions to explore. Limitation 1 is a concrete list of when not to offer it, which Zeph can act on. The item is narrower than the Stoicism framework.
9. Fit for Zeph: PASS. Zeph can offer one gentle "the Stoics had a small exercise for this: picture it gone for a moment, then turn back to it", attributed and hedged, and knows when to stop.

## Failures to fix
None.

Two optional polish notes, not failures:
- `explanation` still says people might be drawn to it "after a loss that caught them off guard". To match indicator 3 and applicability 2, add "once it no longer feels raw".
- In FC-012, "raised it for the rest" is a little broader than the ledger's "raised it for those low in it" (the round-1 suggestion was just as loose). "For those low in it" would be closer, if it fits within the 300 characters.

---

# Critique: negative-visualisation — re-run round 1 (2026-12-06, issue 02, practice)
Verdict: REVISE
Lint: PASS

Checked: `./kp lint negative-visualisation` gives PASS. A script compared each of the 29 claims with the ledger: every id is green-lit, every `type` and `epistemic_status` matches, every evidence source is a URL the ledger lists for that claim, every statement is under 300 characters, and no listed source goes uncited. Baer 2019 is in the ledger for FC-036. FC-027, FC-040, FC-041 and FC-043 are not used anywhere. There is no older-adults entry, no Spencer & Norem, and no spin-off (voluntary discomfort, memento mori, mental subtraction, last-month exercise) offered as a practice. Mental subtraction and the last-month exercise appear only as labelled parallels ("a related exercise").

## Checklist
1. No overclaiming: PASS. Ancient reasons are always attributed ("The Stoics argued", "Seneca's advice"). "Neither reason has been tested directly" is in `mechanism`. Modern work appears only as "related exercises suggest". Harms are worded "may not suit" or "could add". FC-042 is hedged as a Stoic view in applicability 4. No Contested claims.
2. Claims match the ledger: FAIL. FC-028 says "signs it works are valuing ordinary things and people more". The ledger says "doing what the Stoics meant", and the claim is `theoretical`, so this is stronger than the ledger and reads as fact (see failure 1). Every other claim keeps the ledger's meaning. FC-038 keeps "in some groups". FC-036 says what Zeph does, not that the practice harms. FC-022 and FC-023 match.
3. Indicators: PASS. There are 5, each something a person says, in everyday words and grounded (FC-006, FC-005, FC-007, FC-001). Each signals that the idea fits the moment, and the loss contrast plus the "no longer raw" condition set it apart from gratitude, savouring and worry.
4. No diagnosis: PASS. Clinical words appear only in source titles. Hoyer's sample is "outpatients whose worry was severe enough for clinical care". Trauma is never labelled ("brings back a painful past event").
5. Plain English: FAIL. FC-034's statement says "the mental-subtraction authors" and never explains the term (see failure 2). Everything else is explained at first use (rumination, catastrophising, savouring, defensive pessimism, drifting scores), and there are no banned words.
6. Limitations: PASS. There are 7. They cover when not to offer it, the backfire risk, FC-026's two versions, look-alikes, and the three ledger Myths (FC-018, FC-019, FC-020), each corrected. The myths are real ledger Myths.
7. Kindness: PASS. Nothing blames anyone, including parents. The kissing example is softened.
8. Operational: PASS. The item gives when to offer it (feeling fairly steady, a loss no longer raw, clinging to something rather than chasing an outcome), how to offer it (gently, check how it lands, drop it if it brings dread) and what not to assume. It is narrower than the Stoicism framework.
9. Fit for Zeph (practice): PASS. Zeph can suggest the brief version as something to try, with clear steps and a clear point to stop.
10. Right type: PASS. It is something to do.
11. origins: n/a
12. reflection_questions: n/a
13. misreadings: n/a
14. steps: PASS. There are 5, brief version only (FC-026). Each can be done with no other source, each has an "about" time and something to notice, and none is credited to a study. They follow FC-024 (start small), FC-002, FC-025 (sizing up the loss and what is up to me, worded without credit to a study), FC-006 and FC-032 (stop if it loops). The long worst-case version is never a step.
15. dose: PASS. It rests on FC-022 (a `finding`) with FC-023's hedge. `try_for` contains the ledger's sentence word for word. All package numbers are attributed to "the one trial". The note that a short go needs a mild subject uses FC-023's wording. The "brief steps take a few minutes" note fits FC-023's "rough guide, not a tested number". FC-043 is not used.
16. signs_its_working: PASS. There are 6, each a change the person could notice and say. The FC-029 sign is labelled "what the Stoics hoped for". The FC-030 sign is worded as weak ("one small trial saw only a hint of this, with nothing to compare it to").
17. obstacles: PASS. There are 6, each felt from the inside, each with a way through the person can do next time. FC-033's way through says plainly that it "departs from Epictetus and has not been tested". FC-031 is credited to Epictetus. FC-035 says no study shows a fixed time helps, and the manual is not its only support. FC-034 is worded as a guess with an untested fix (optional polish below).
18. not_when: PASS. There are 6: crisis → safety path (FC-036), worry and "what if" thoughts (FC-037), caring for someone dying or expecting a real loss (FC-014), recently bereaved with "common in some groups" and "could add self-blame" (FC-038), spoiling happy moments (FC-012), and a painful past event or rising feeling (FC-039). Each is a situation Zeph can see, each `why` says what Zeph does instead, and each id is a green-lit `limitation`. Every safety point in the ledger is covered, with FC-015 under FC-037 and limitation 1.
19. Links: PASS. `trying-to-control-the-uncontrollable` exists. The fit is stated in applicability 4 and in the research's link candidates, hedged as a Stoic view (FC-042) with the clinging-vs-chasing caveat. No rumination or catastrophising links.
20. No field of another type: PASS. No `origins`, `reflection_questions` or `misreadings`, and nothing moved into `content` (which is `{}`).

Also checked: the Stoic Week handbook (T4) is never the only support for any claim (FC-023, 024, 025, 026, 029, 032, 035, 036, 039 and 042 each have a T1 source too). The Holmes 2007 `author_note` and the Layous and Li `year_note` entries are fine, and their `publication_year` matches the journal issue. The `approval` block from 2026-12-04 is the same as in the other re-run items, so it is not a failure.

## Failures to fix
1. `claims` FC-028 `statement`: "signs it works are valuing ordinary things and people more" states a `theoretical` view as fact, and is stronger than the ledger's "doing what the Stoics meant". → Change it to e.g. "On Marcus Aurelius's view, think how eagerly you would seek the good things you have if you lacked them; signs it is doing what the Stoics meant are valuing ordinary things and people more. …" (stay under 300 characters).
2. `claims` FC-034 `statement`: "the mental-subtraction authors" is unexplained jargon. → Change it to e.g. "the authors of studies where people imagined a good thing had never happened speculate…", or explain the term in the same sentence (stay under 300 characters).

Optional, not failures:
- Obstacle "Goes flat" `way_through`: "Researchers only guess" could name whose guess it is, to match FC-034, e.g. "The authors of a study on a related exercise only guess…".
