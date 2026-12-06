# Critique: self-compassion — round 1 (2026-12-06)
Verdict: REVISE
Lint: PASS

## Checklist
1. No overclaiming: FAIL — `dose.how_long` says "the one trial that tested a home dose". The ledger only says FC-013 is the one T1 self-guided dose Zeph may use; MSC and Smeets also set home practice. `obstacles[2].way_through` and `steps[4].notice` call fear of self-kindness and pushback "common", but FC-022 gives no rate ("some people, especially those very hard on themselves"). Everything else holds: edge over active courses gives both sides (FC-009); links with distress are called links (FC-006); Gilbert's systems are his view; backdraft is the founders' view and "no study has measured" it; the measurement debate is called debated (FC-011).
2. Claims match the ledger: PASS — 36 green-lit ids. No FC-015, FC-033, FC-035 and no Wohl 2010. Kind and status copied, sources per claim are in the ledger, statements are no stronger than the ledger. Mistretta & Davis as 2025 (Crossref) with a year_note about the ledger's "2024" is fine: same DOI, same paper, just early-online vs issue year.
3. Indicators: PASS — 7 everyday signs, each tied to a scale item (FC-001), FC-002, FC-037, FC-018/FC-020 or FC-013, as listed in the research's grounded signs. None names the item. The "would comfort a friend but is harsh with themselves" and "being hard on myself keeps me going" signs set it apart from loving-kindness and reappraisal.
4. No diagnosis: PASS — no labels about the person; "depression/anxiety" appear only as study outcomes or as "never a treatment for". No parent-blaming (the last limitation forbids it).
5. Plain English: FAIL — "narcissism" (limitation 5, FC-019 statement) is never explained. The rest is plain; "waitlist" is glossed as "doing nothing".
6. Limitations: PASS — 9. Contested edge, weak spots, dose source, four myths fixed (lazy, selfish, self-pity "It can sound like…", quick fix), look-alikes (self-esteem, mindfulness, loving-kindness), what not to assume.
7. Kindness: PASS — nothing judging. Harsh self-talk is framed as something people do for reasons.
8. Operational: PASS — applicability gives the situation, what the person says, and the hedge for each link. Explanation gives three things to explore. It is narrower than the framework (the Break and its uses).
9. Fit for Zeph (practice): FAIL — the steps (the Break, about 3 minutes) can be suggested as written, but the dose and the "No time" obstacle send the person to a 20-minute "guided recording" / "longer practice" the item never describes or supplies. Act can't plan or review a go the person can't do from this item.
10. Right type: PASS — something to try; the lens pieces (three systems, common humanity) are left out as spin-offs.
11. origins: n/a
12. reflection_questions: n/a
13. misreadings: n/a
14. steps: PASS — 6 steps, each with what to do, "about" times (never credited to a study, per FC-028), and what to notice. No technique name left unexplained; hand on heart is optional; the friend fallback is there.
15. dose: FAIL — the numbers match FC-013 as the trial's ask (20 minutes, asked once a day, people managed 3–4 days a week, 3 weeks) and `try_for` says no daily-life dose has been tested for the Break (FC-029). But "the one trial that tested a home dose" overclaims (see 1), and `how_long` gives no way to fill 20 minutes with what this item teaches (see 9).
16. signs_its_working: PASS — 7 changes a person could notice and say, each on a Green-Light sign (FC-008, FC-020, FC-016, FC-018, FC-019, FC-005, FC-013).
17. obstacles: FAIL — 5 of 6 are good: backdraft is worded as the founders' view, never measured, with "stop if too much"; going soft, undeserving, fake words and expecting relief all have a real next step. "No time or forgetting" `feels_like` is about missing days of "the longer practice", which the item never sets out (see 9). The "common" claim is in obstacle 3 (see 1).
18. not_when: PASS — all four Green-Light safety points are there, each on a green-lit limitation claim. Overwhelm or trauma (FC-025): "may not suit on their own", steady them, stop, suggest a therapist. Fear plus self-hatred (FC-022): go slower, don't stop. Crisis (FC-026): Zeph's safety path. Meditation makes them anxious or low (FC-024): "can sometimes", switch to the Break or stop. No "MSC is not therapy", no Lindahl figures, no rates, no "spiritual bypass".
19. Links: PASS — the 6 targets match the owner's choice and the Green-Light. Each hedge in applicability matches the ledger: perfectionism, compared with no course and unclear against active courses; shame, one study against active writing, plus the guilt side; impostor, one trial; procrastination, a link only with no trial; anxious-attachment, links only, no trial, aimed at self-blame; rejection-sensitivity, one experiment, nothing shows sensitivity itself drops. Leary Studies 2–3 are not presented as practice effects.
20. No field of another type: PASS — no origins, reflection_questions or misreadings, and none of them tucked into `content` (which is `{}`). Spin-offs (letter, imagery, self-forgiveness, three-systems concept, common-humanity concept) are absent as practices or lenses; the letter appears only in a source quote, and the writing study only as evidence for the shame link.

Also checked: the framework block matches frameworks.json exactly. Slug, name, type (practice) and framework match the seed in `../src/companion/seed/knowledge_base.yaml`.

## Failures to fix
1. `dose.how_long`: "in the one trial that tested a home dose" claims more than the ledger shows → write "in one trial (women with body-image worries)".
2. `dose.how_long` and `obstacles[5]` ("No time or forgetting"): the item points to a 20-minute guided recording / "longer practice" it never supplies, while the steps take about 3 minutes → say plainly in the dose that the 20 minutes was a guided recording used in that trial and is not part of these steps, and that the Break itself takes about 2–3 minutes. Keep the FC-013 wording and the FC-029 note. Rewrite the obstacle's `feels_like` around the Break, e.g. forgetting to use it when stress hits or skipping days and feeling they have failed. Keep the "3 to 4 days a week and still improved" point, credited to the recording trial.
3. `obstacles[2].way_through` ("fear of self-kindness is common in people who are hard on themselves") and `steps[4].notice` ("which is common"): no rate in FC-022 → "some people who are hard on themselves feel this" and "which is fine to notice".
4. `limitations[4]` and the FC-019 claim `statement`: "narcissism" is unexplained → add a short gloss, e.g. "narcissism (an inflated, self-centred view of yourself)".

# Critique: self-compassion — round 2 (2026-12-06)
Verdict: PASS
Lint: PASS

## Round 1 failures re-checked
1. `dose.how_long` overclaim: FIXED. It now says "used in one trial (women with body-image worries)".
2. Dose and obstacle point to a practice the item doesn't give: FIXED. `how_long` says the 20 minutes was a recording from that trial, "not part of these steps", and that the Break takes about 2 to 3 minutes. The FC-013 wording (asked once a day, managed 3 to 4 days a week, 3 weeks) and the FC-029 note in `try_for` are kept. `obstacles[5].feels_like` is now about forgetting or skipping the Break. The new `way_through` is fine:
   - Tying the Break to "noticing the harsh voice after a slip" is a practical next step that fits FC-028's "when you notice".
   - "managed about 3 to 4 days a week and still improved" matches FC-013 (mean 3.6 days; gains against the waitlist among completers). The ledger itself suggests this point for this obstacle (FC-015 Notes).
   - "the one trial of a longer recording" is the same single trial (the ledger: "the only T1 dose is one waitlist trial"). It is not a wider claim that no other trial exists. Optional polish: "in that trial".
3. "common" with no rate: FIXED. `obstacles[2]` now says "Some people who are hard on themselves feel this", and `steps[4].notice` says "which is fine to notice". The "common" left in limitations ("a common belief") is about myths, not a rate, so it is fine.
4. "narcissism" unexplained: FIXED. It is glossed in `limitations[4]` and the FC-019 statement.

## Regression check
Counts are the same: 9 limitations, 6 steps, 6 obstacles, 4 not_when, 36 claims, the same 6 targets. No other field changed in a way that breaks any check from round 1. Checklist items 1, 5, 9, 15 and 17 now PASS. All other lines stay PASS, or n/a for fields of other types.

## Failures to fix
None.
