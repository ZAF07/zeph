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
