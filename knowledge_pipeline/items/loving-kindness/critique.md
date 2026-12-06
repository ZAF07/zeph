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

---

# Critique: loving-kindness — round 1 (re-run, issue 02, 2026-12-06)
Verdict: REVISE
Lint: PASS

`unset VIRTUAL_ENV; ./kp lint loving-kindness` passes. `./kp tier --audit loving-kindness` passes (warnings only: FC-005 and FC-024 rest on same-origin sources). A script check found all 34 claim ids are green-lit, each `type` and `epistemic_status` matches the ledger, and every evidence source is one the ledger lists for that claim. No DO NOT USE id (FC-021, FC-041) is cited, and FC-020 / Schlosser 25.6% is absent. No Lindahl or Farias figure appears; FC-044 keeps only "not uncommon", with "Zeph gives no rate". Nothing says "spiritual bypass". The spin-offs are absent: no security priming, planned acts of kindness, sympathetic joy, mindful breathing or rejection/attachment content.

Owner decisions respected: `links.targets` is empty, and not_when[2] (someone hurting them now) stays hedged ("may not suit… could add pressure or blame", FC-034).

**Claim count (34).** Item-craft says "Aim for 4–7 claims". That is guidance, not a rule, and lint does not enforce it. For a practice it is not a real problem here. Every claim is green-lit and is used by some field: steps (FC-031/032/033/034/029), dose (FC-028/049), signs (FC-030/035/036/015/004), obstacles (FC-047/011/016/017) and not_when (FC-042/043/045/046/048). Without them, the per-field wording could not be traced to the ledger. The cost is length only. A small gap goes the other way: limitations[0] rests on FC-018, the compassion contrast in `definition` and limitations[2] on FC-025, and indicators[2–3] on FC-026. All three are green-lit, but none is carried as a claim, and the approved version had the same gap. It is optional to add them; I am not failing it.

## Checklist
1. No overclaiming: FAIL — two per-type sentences say more than their claims. obstacles[4] says "This is common with this practice", but FC-015 is one training study. not_when[0] says "practising less often helped" as a general fact, but that comes from FC-045's specially chosen interview group and is cited to FC-043. Everything else is hedged: "one theory… one lab", "in one trial", the vagus point is two-sided, nothing says "causes", and nothing says it lasts or helps health.
2. Claims match the ledger: PASS — the meaning and status are copied for all 34. FC-016 ties 82% to "the online trial", and FC-027 says "most people dropped out" of one online course. Neither is a rate claim, so they meet the FC-047 rule.
3. Indicators: PASS — there are 5, in everyday words, grounded in FC-001/FC-004 and in FC-026 (green-lit, hedged), and none names the item. Together they are about goodwill towards others, which sets this item apart from self-compassion, gratitude and savouring.
4. No diagnosis: FAIL — claim statements use "symptoms": FC-010 "for PTSD symptoms" and FC-048 "symptoms got clearly worse". Both are about trial samples, not the person, but the checklist bars the word. PTSD appears only in "never offer it as a treatment" rules and in the trial sample. Indicator[3] (caring for a parent) blames no parent.
5. Plain English: FAIL — the main text is clear and has no banned words, but some claim statements use unexplained stats terms. FC-011 says "randomised trials" and "not significant". FC-036 says "a meta-analysis" (only FC-006 explains it) and "an uncontrolled pilot". FC-030 says "a matched imagery task".
6. Limitations: PASS — there are six. The look-alikes are named (self-compassion, compassion meditation, gratitude/savouring as routing only). Four myths are corrected (always calming, vagus, love yourself first, forcing love). Not-a-treatment, no chat evidence, and meditation difficulties are covered with no figures.
7. Kindness: PASS — "warm feelings may come slowly… and that is normal", "nothing seems to happen" is met with "the wish itself is the practice", and goodwill set apart from excusing or making up.
8. Operational: PASS — applicability gives triggers and how to offer it (gently, as a choice, start easy, a few minutes, check after, slow down or stop). Limitations say what not to assume. The item is specific, not a repeat of the mindfulness framework.
9. Fit for Zeph (practice): PASS — Zeph can suggest a few minutes with clear steps, an optional self part and an optional difficult-person part.
10. Right type: PASS — something to try.
11. origins: n/a
12. reflection_questions: n/a
13. misreadings: n/a
14. steps: PASS — there are 9, each doable without another source, each with what to do, how long and what to notice. The order follows FC-031/032. The difficult person is "someone from your past you… could forgive a little. Never pick someone who is hurting you now" (FC-034). Timings are never credited to a study, and step 1 says "a rough guide, not a timing from a study" (FC-033). The informal daily wish is "if you like" (FC-029).
15. dose: FAIL — `how_long` opens with a bare "about 15 to 20 minutes a sitting" before "the 2008 trial used…". That reads as a recommended dose, which the Do-Not-Assert list forbids (FC-028). `how_often` ("the trial used…") and `try_for` ("the trial ran about 7 weeks… no dose for everyday practice on your own has been tested", FC-049) are right. The `fact_check_id` FC-028 is a finding.
16. signs_its_working: PASS — there are 6, each something the person could notice and say, each hedged to its claim ("as people in one trial reported", "at least straight after a sitting"). The grudge one is worded as the Buddhist manual's view (FC-004).
17. obstacles: PASS on shape — there are 6, each `feels_like` is from the inside and each `way_through` is doable. obstacles[4]'s overclaim is counted under line 1.
18. not_when: PASS on coverage — all five green-lit safety points are covered. Every id is a `limitation` claim (FC-043, FC-042, FC-034, FC-048, FC-046). "Hearing voices" appears only in the crisis entry. The crisis and current-harm entries route to Zeph's safety path. The harms are worded "may not suit", "could add pressure or blame" or "not a tested risk", never "proven to harm". not_when[0]'s generalised sentence is counted under line 1.
19. Links: PASS — `targets` is empty by owner decision. The fact-check drops both candidates: rejection-sensitivity (FC-040 went against it) and anxious-attachment (FC-038/039).
20. No field of another type: PASS — no origins, reflection_questions or misreadings, and nothing has been moved into `content` (`{}`).

## Failures to fix
1. `dose.how_long`: the bare "about 15 to 20 minutes a sitting" reads as a recommended dose → e.g. "the 2008 trial used guided sittings that grew from 15 to 22 minutes; no everyday dose has been tested".
2. `obstacles[4].way_through`: "This is common with this practice" overstates one study (FC-015) → e.g. "In one study it took more effort than breath meditation; try shorter sittings, and people in that study came to like it more with practice."
3. `not_when[0].why`: "practising less often helped" generalises from FC-045's specially chosen group → e.g. "Meditation can sometimes stir up fear or old memories; in one study of meditators who had had hard times, many found it eased when they practised less." Keep FC-043, or cite FC-045 (also a limitation claim).
4. Claim statements (keep each under 300 characters):
   - FC-010: "for PTSD symptoms" → "for PTSD distress".
   - FC-048: "symptoms got clearly worse" → "distress got clearly worse".
   - FC-011: "Across randomised trials, the gain in life satisfaction was small and not significant" → "Across trials that assigned people by chance, the gain in life satisfaction was small and could have been chance".
   - FC-036: "a meta-analysis" → "a review pooling many studies", and "an uncontrolled pilot" → "a small early study with no comparison group".
   - FC-030: "a matched imagery task" → "a similar task imagining people without wishing them well" (or "a closely matched imagining task").

---

# Critique: loving-kindness — round 2 (re-run, issue 02, 2026-12-06)
Verdict: REVISE
Lint: PASS

`unset VIRTUAL_ENV; ./kp lint loving-kindness` passes. The first try hit a Crossref 429 rate limit, and the retry passed. `./kp tier --audit loving-kindness` passes (warnings only: FC-005 and FC-024 rest on same-origin sources). A script check over all 37 claims found:
- every id is green-lit;
- each `type` and `epistemic_status` matches the ledger;
- every evidence source is listed in the ledger for that claim;
- each claim has a `supports` row and a statement under 300 characters;
- all 22 sources are cited.

Gilbert et al. 2011 (10.1348/147608310X526511) is the ledger's T1 source for FC-018, and it is cited only there.

How each round-1 failure was fixed:
1. `dose.how_long` now reads "the 2008 trial used guided sittings that grew from 15 to 22 minutes; no everyday dose has been tested". It no longer gives a bare dose. Fixed.
2. `obstacles[4].way_through` now reads "In one study it took more effort than breath meditation…". Fixed.
3. `not_when[0].why` is hedged to "in one study of meditators who had had hard times", and it now cites FC-045, a limitation claim. Fixed.
4. "symptoms", "randomised", "not significant", "meta-analysis", "uncontrolled pilot" and "matched imagery task" are gone from the statements. The only leftover hit is the framework block, which is copied exactly. Fixed. The FC-010 rewording added a new problem; see line 2.

The new claims are FC-018 (finding, emerging, worded "goes with", never "causes"), FC-025 (definition, supported, the Visuddhimagga view attributed) and FC-026 (mechanism, theoretical, "might help", never "helps"). All match the ledger. Text that rested on them before (limitations[0], the compassion contrast, indicators[2–3]) is now traceable.

The prior special checks still pass:
- no FC-020, FC-021 or FC-041, and no 25.6%;
- no Lindahl or Farias figures, and no "spiritual bypass";
- the spin-offs are absent;
- 82% appears only as "the online trial lost 82%", which is not a rate;
- step timings are never credited to a study;
- "hearing voices" appears only in the crisis entry, and the crisis and current-harm entries go to the safety path;
- harms say "may not suit" or "could add pressure or blame";
- the views are attributed;
- there is no diagnosis of the person and no parent-blaming;
- `targets` is empty by owner decision.

Claim count 37: as in round 1, this is length only, not a failure.

## Checklist
1. No overclaiming: PASS — the round-1 overclaims are fixed and nothing new overclaims in the main text or the per-type fields.
2. Claims match the ledger: FAIL — FC-010 now says loving-kindness "did as well as a standard trauma therapy". The ledger says "no worse than": a non-inferiority result (it was not worse by more than a set margin), not a finding that the two were equal. That is stronger than the ledger. Everything else matches.
3. Indicators: PASS — 5, everyday, grounded (FC-001, FC-004, FC-026 now carried), none names the item.
4. No diagnosis: PASS — "symptoms" is gone. PTSD appears only in the trial sample and in "never a treatment" rules.
5. Plain English: PASS — the claim statements are plain now. "Trials with a fair comparison group" (FC-011) is a loose but acceptable plain wording.
6. Limitations: PASS — unchanged from round 1.
7. Kindness: PASS — unchanged.
8. Operational: PASS — unchanged.
9. Fit for Zeph (practice): PASS — unchanged.
10. Right type: PASS.
11. origins: n/a
12. reflection_questions: n/a
13. misreadings: n/a
14. steps: PASS — unchanged (9 steps, timings not credited to a study, FC-034 difficult person from the past only).
15. dose: PASS — every part is worded as "the trial used", plus "no everyday dose has been tested" (FC-028, FC-049).
16. signs_its_working: PASS — unchanged.
17. obstacles: PASS — obstacles[4] is hedged to one study.
18. not_when: PASS — five entries, every id a limitation claim (FC-045, FC-042, FC-034, FC-048, FC-046), and every green-lit safety point covered.
19. Links: PASS — empty by owner decision, and the fact-check drops both candidates.
20. No field of another type: PASS — none; `content` is `{}`.

## Failures to fix
1. `claims[FC-010].statement`: "did as well as a standard trauma therapy on PTSD distress" → "were no worse than a standard trauma therapy for PTSD distress" (the ledger's non-inferiority wording).
