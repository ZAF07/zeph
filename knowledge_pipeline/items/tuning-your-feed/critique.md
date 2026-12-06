# Critique: tuning-your-feed — round 1 (2026-12-06)
Verdict: REVISE
Lint: PASS

## Checklist
1. No overclaiming: PASS. Every result is tied to "one trial, young adults, 6 weeks, on social media". The link wording carries FC-008, FC-012, FC-038 and FC-041 in `applicability`, `explanation` and `limitations`. Less comparing in general is never promised. The mechanism is given as the authors' views ("Nobody knows how it works"). Passive scrolling is written as contested (FC-045). The one slip is in `signs_its_working` (see 16).
2. Claims match the ledger: FAIL. All 40 ids are green-lit. Kind and status are copied, every evidence source is listed under its own claim, no statement is over 300 characters, and wording is no stronger than the ledger. Source details match the ledger and Crossref: Perren 2012 has doi null and is cited via ijcv.org; Patel 2026 has its author_note; Borgdorf 2024 names are as Crossref gives them. But FC-041's statement says "all with raised symptoms", a diagnosis-flavoured word the Do-Not-Assert list and check 4 rule out (see failure 2).
3. Indicators: PASS. There are 6, all everyday say/do signs. Each is grounded in the research's "Everyday signs" (R-01/02/03/09/14/19). None names the item. Together they set it apart from detox and screen-time limits: the person wants to keep the app, and "I know it's fake" still stings.
4. No diagnosis: FAIL. FC-041 says "raised symptoms". Everywhere else the sample is described plainly as "raised low-mood, worry or attention scores".
5. Plain English: PASS. CBT is explained in FC-002 and FOMO at first use in the mechanism. No banned words. The d values in claims always come with "small/large amount".
6. Limitations: PASS. There are 13. Known / not known is up front. Look-alikes are covered: detox, screen-time limits, "posts are fake", self-compassion, savoring, Heart of Joy (envy only), mindfulness. Both myths are corrected (FC-043, FC-044). Results are stated honestly: the tutorial's comparing and FOMO results survived correction; loneliness and time spent did not; body image and eating did not change.
7. Kindness: PASS. Nothing blames. Muting is framed as "about what you see, not a verdict on them", and the Rousseau parallel does not blame parents.
8. Operational: PASS. `applicability` says when to use it and how to word the evidence. `explanation` gives four things to explore. `limitations` say what not to assume. It is far narrower than the interpersonal-psychology framework.
9. Fit for Zeph (practice): PASS. Zeph can offer it as something to try, with clear steps and honest labels.
10. Right type: PASS. A practice.
11. origins: n/a
12. reflection_questions: n/a
13. misreadings: n/a
14. steps: PASS. All 7 steps can be followed without another source. Each step's evidence label matches FC-042 and the Green-Light map: steps 1 to 3 are the tested core "only together"; step 1's timing and step 7 are suggestions; step 4 is optional, untested and marked as a Buddhist view plus the authors' guess, with the null pilot stated; step 5 is indirect (one adult lab experiment, one with children) plus Rousseau's view; step 6 is the optional break with its costs. Step 3 uses "deepen a friendship with or get to know better". There is no "posts are edited" step, and no Stoic text appears in any step.
15. dose: PASS. It rests on FC-040: three modules of about 15 minutes, one every 2 weeks, over 6 weeks, nothing measured after. Doing it alone, other amounts and whether effects last are said to be untested. The per-scroll use is labelled a suggestion.
16. signs_its_working: FAIL. Sign 4 ("spend a bit less time on the apps without having tried to") rests on FC-010's self-reported time drop, which did not survive correction. Sign 5 (loneliness) carries that hedge; sign 4 does not.
17. obstacles: FAIL (minor). All six are felt from the inside and give something to do. The "rude or petty" obstacle is labelled a view. But "a separate work account is one more option to try" (the "I need it for work" obstacle) is a new suggestion with no claim behind it and no label. That goes against the owner's "be clear what we know" condition.
18. not_when: PASS. All five safety points in the Green-Light are covered with the right ids: crisis goes to the safety path (FC-037); lifeline (FC-035); appearance or eating worries (FC-036); offline comparing (FC-038); bullying (FC-039), with "block, report, tell someone you trust" marked as a sensible step, not a tested one. Each entry is worded "may not suit", Zeph can see each situation in a chat, and each `why` says what Zeph does instead.
19. Links: PASS. targets = ["social-comparison"]. This is backed by the research's link candidates and the ledger's "KEEP, HEDGED". The required wording appears in `applicability`, and the offline `not_when` stays.
20. No field of another type: PASS. There are no origins, reflection_questions or misreadings, and nothing was moved into `content` (`{}`). The listed spin-offs are absent: there is no muditā concept block, no price-of-the-lettuce lens, no appreciative-joy meditation step, and the break is an optional step only. Past-self comparison appears only as one optional question inside step 5, as the ledger's step map allows. Seneca (FC-031) and Barua & LePine (FC-027) are absent. Epictetus appears only as a labelled parallel in `limitations`. The framework block matches (lint).

## Failures to fix
1. `claims` FC-041 `statement`: "all with raised symptoms" → "all with raised low-mood, worry or attention scores" (shorten elsewhere to stay under 300 characters, e.g. drop "What is known and not known:").
2. `signs_its_working[3]`: the time drop is stated without a hedge → add "though in the trial this drop was small and did not hold up", matching sign 5.
3. `obstacles[0].way_through`: "a separate work account is one more option to try" has no source → mark it "a suggestion, not tested" or drop it.

---

# Critique: tuning-your-feed — round 2 (2026-12-06)
Verdict: PASS
Lint: PASS

## Checklist
1. No overclaiming: PASS. The one slip from round 1 (sign 4) is now hedged. Nothing else changed.
2. Claims match the ledger: PASS. FC-041 now reads "One trial, not replicated; ... all with raised low-mood, worry or attention scores; ..." (256 characters). It keeps every point in the ledger statement and is no stronger. "Not replicated" matches the ledger's "no replication", and the claim's own limitation keeps the caveat that this rests on a search of citing works. Kind (limitation) and status (supported) are copied. 42 claims (round 1 said 40, a miscount), all green-lit per lint, longest 291 characters.
3. Indicators: PASS. Unchanged.
4. No diagnosis: PASS. "symptom" no longer appears anywhere in item.json. The sample is described plainly, as the Do-Not-Assert list asks.
5. Plain English: PASS. Unchanged; the new wording is plain.
6. Limitations: PASS. Unchanged.
7. Kindness: PASS. Unchanged.
8. Operational: PASS. Unchanged.
9. Fit for Zeph (practice): PASS. Unchanged.
10. Right type: PASS. A practice.
11. origins: n/a
12. reflection_questions: n/a
13. misreadings: n/a
14. steps: PASS. Unchanged.
15. dose: PASS. Unchanged; rests on FC-040.
16. signs_its_working: PASS. Sign 4 now ends "though in the trial this drop was small and did not hold up." This matches FC-010's note that the self-reported time drop did not survive correction, and matches sign 5's hedge.
17. obstacles: PASS. `obstacles[0].way_through` now labels the work account "(a suggestion, not tested)", which meets the owner's "be clear what we know" condition.
18. not_when: PASS. Unchanged; all five Green-Light safety points still covered.
19. Links: PASS. targets = ["social-comparison"], unchanged.
20. No field of another type: PASS. Version keys are the practice set only; `content` is `{}`.

## Failures to fix
None.
