# Critique: loving-kindness — round 2
Verdict: REVISE
Lint: PASS

`./kp lint loving-kindness` passes. `./kp tier --audit loving-kindness` passes (27 claims, 26 usable, 26 green-lit; warnings only: FC-005 and FC-024 rest on same-origin sources). I re-read item.json in full and re-ran every check.

How each round-1 failure was fixed:
1. limitations[0] now reads "In one questionnaire study, people who were very self-critical tended to find kindness towards themselves hard, even frightening". It is hedged and matches FC-018's Thin status. Fixed.
2. FC-006 now cites only zeng-2015. The active-control result against relaxation is gone, so FC-006 is about waitlist comparisons only. FC-008 and the item keep "not clearly better". Fixed.
3. indicators[4] now reads "asks for a short meditation for being kinder towards other people, rather than one for calming down". It no longer names the item. Fixed.
4. indicators[2] now reads "says they keep snapping at or feeling irritated by people over small things … and wishes they felt more goodwill". It is grounded in FC-004 (ill will) and FC-026 (anger, proposed). It is separate from [1] and is not a low-mood sign. Fixed.
5. The Visuddhimagga is explained in FC-004 and FC-019, "one review that pooled many studies" replaces "meta-analysis" in FC-008, PTSD is explained in limitations[1], "non-religious" replaces "secular" in limitations[4], and "other helpful activities" replaces "active alternatives" in FC-006. FC-004 dropped its "not the same as liking" sentence to fit under 300 characters, and that point remains in limitations[2] ("Goodwill is also not liking someone, clinging to them…"). All statements are under 300 characters, the longest being FC-005 at 298. Fixed.

Re-check of the rest: the source records are unchanged from round 1, and all of them passed then. That covers Crossref for all 12 DOIs, Gu 2022's first six authors with the note, and the Visuddhimagga edition and locators. All 13 sources are still cited by a claim.

## Checklist
1. No overclaiming: PASS — the theory and single studies are hedged ("one theory … rests mostly on one lab's trials", "in one trial", "in one questionnaire study", "in one training study"). There is no "causes", no lasting-change claim and no health benefit. FC-021 is absent.
2. Claims match the ledger: PASS — 9 green-lit claims. `type` and `epistemic_status` are copied, and only ledger sources are cited for each claim, each with a `supports` row. Waitlist and active-control evidence are now kept apart (FC-006 and FC-008). No unledgered study details.
3. Indicators: PASS — there are 5, in everyday words, grounded in FC-001, FC-004, FC-005 and FC-026, and none names the item. The grudge one says "without having to forgive them or make up". The carer one frames the irritation as creeping in over a long time and the wish as the person's own, with no hint of failing. Together they are about goodwill towards other people, which sets this item apart from self-compassion (own pain), gratitude-practice and savouring (good things not registering).
4. No diagnosis: PASS — PTSD and depression appear only in "never offer it as a treatment" rules.
5. Plain English: FAIL — the main text and statements are now clear, but three claim fields still use unexplained terms. I missed these in round 1. FC-001 `scope` says "Modern secular versions". FC-008 `scope` says "an active comparison". FC-008 `limitations[0]` says "A broader meta-analysis … found gains held against active alternatives". No banned words.
6. Limitations: PASS — the look-alikes are named. All four myths are corrected, and the vagus one is two-sided. Waitlist and active-control results are kept separate. The no-chat-evidence point is included.
7. Kindness: PASS — "warm feelings may come slowly, a little, or not at all, and that is normal". Goodwill is set apart from liking, excusing or making up.
8. Operational: PASS — `applicability` gives three triggers and how to offer it: gently, as a choice, start easy, a few minutes, check afterwards, slow down or stop. limitations[0] says kindness to oneself can feel hard, credits backdraft to self-compassion teachers, gives ways to slow down, and gives a stop-and-seek-support rule labelled as Zeph's own safety default. The item is a specific practice, not a repeat of the framework.
9. Fit for Zeph: PASS — Zeph could gently offer a few minutes of wishing someone easy well, and knows when to slow down and when to stop.

## Failures to fix
1. Plain English in claim fields (I missed these in round 1; the fix is wording only):
   - `claims[FC-001].scope`: "Modern secular versions" → "Modern non-religious versions".
   - `claims[FC-008].scope`: "The few trials that used an active comparison" → "The few trials that compared it with another helpful activity".
   - `claims[FC-008].limitations[0]`: "A broader meta-analysis of compassion-based programmes found gains held against active alternatives" → "A broader review pooling trials of compassion-based programmes found gains held against other helpful activities".
