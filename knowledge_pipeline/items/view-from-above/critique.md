# Critique: view-from-above — round 2
Verdict: PASS
Lint: PASS

All 7 round-1 failures are fixed. `./kp lint view-from-above` passes. `./kp tier --audit view-from-above` passes (21 claims, 18 usable, 18 green-lit). I re-read item.json in full and re-ran every check.

How each round-1 failure was fixed:
1. There are now 9 claims: FC-001, 003, 005, 006, 011, 012, 013, 015 and 016. FC-002, 004, 009, 010, 017 and 018 are gone. There are 14 sources, and every one is cited by a remaining claim. The six orphaned sources are gone. The mechanism no longer has the "lived physics" sentence. The look-alike limitation says "Looking back at one memory as an observer is a near view, not a cosmic one" in place of the Kross and Ayduk wording. The tiny distance-cue sentence is gone.
2. The grudge indicator is replaced by "says they'll still be embarrassed about this in ten years". It is grounded in FC-006 (looking at a stressor from far in the future) and the time half of FC-001.
3. "A small slight" now reads "a slight".
4. "Aimed at vanity" now reads "and ends 'these are what our vanity is about'". The old limitation is split into "Don't sound dismissive" (an invitation the person can turn down; they do the zooming out; never "doesn't matter in the grand scheme") and "When it may not fit, and when to stop" (not for grief, danger or a real injustice; a sign to watch for, "describes replaying the event as if it's happening again"; a stop rule when they feel scared, powerless, smaller or more alone).
5. "Threat" is glossed as reacting "as if it was more than they could handle". "Citizen of the cosmic city" is glossed in both places.
6. The Leopold source's publisher is now "B. G. Teubner (Leipzig)". 1908 matches the Perseus citation.
7. The IEP dates are kept with `dates_from`. I checked them: `https://iep.utm.edu/wp-json/wp/v2/posts?slug=hadot` returns `"date":"2011-10-10T04:24:47","modified":"2026-11-06T17:49:38"`, so 2026 and both dates are supported.

FC-012's shortened statement leaves out "did not raise wellbeing as positive awe did". That makes it narrower than the ledger, not stronger, and the evidence summary still records the result. Not a failure.

## Checklist
1. No overclaiming: PASS — the findings are written as related techniques: "Lab studies suggest", "Studies suggest", and in the `mechanism`, "Related techniques studied today suggest possible routes". There is no "causes" and no effect size. Ancient views are credited to Marcus ("In the notes of Marcus Aurelius…", "he writes", "Marcus's own Greek…"). Long's 12.24 is cited only as `qualifies`, as "not the Greek's meaning". No contested claim remains. The Do-Not-Assert list is respected.
2. Claims match the ledger: PASS — 9 claims, all green-lit. `type` and `epistemic_status` are copied correctly, and each claim cites only sources the ledger lists for it, with at least one `supports`. The hedges are carried: FC-005's "link, not a proven cause" and small effect; FC-006's one lab and questionnaire link; FC-013's "can sound dismissive". All study details (182 introductory psychology students, heart and blood-vessel measures, 12 publications and 49 effects, seven studies each) are in the ledger. Nine is above the 4–7 aim, but each one is used.
3. Indicators: PASS — there are 5, in everyday words, and none names the item.
   - 1 ("will follow me forever" / "everyone will remember this"): grounded in FC-001 and FC-003.
   - 2 (stung for days by one bad comment on a post): grounded in FC-003 (fame, praise).
   - 3 ("end of the world", can't picture anything past it): grounded in FC-006.
   - 4 (embarrassed in ten years): grounded in FC-006.
   - 5 (wants to "zoom out"): grounded in FC-001.
   Together they are about the scale of time and of the scene. That fits this item better than Stoic "examining impressions" (testing one judgement up close) or reappraisal (a new meaning). None describes running from the problem, so they don't point to avoidance. The reliving sign now sits only in the "may not fit" limitation, where it belongs.
4. No diagnosis: PASS — no clinical labels, no "symptoms", and "A match is a hypothesis, not a fact about the person" is there.
5. Plain English: PASS — "threat" response, citizen of the cosmic city, reappraisal tactics, meta-analysis and examining impressions are each explained where they appear. No banned words.
6. Limitations: PASS — 6 entries. The look-alikes are named: examining impressions, reappraisal, the observer view, "this too shall pass" and avoidance. The myth (FC-016) is corrected. "No controlled study" (FC-011) is there, along with "never that it is proven".
7. Kindness: PASS — the person's trouble is never sized by Zeph, and "never telling someone their trouble does not count" is backed by a concrete "never says" rule.
8. Operational: PASS — `applicability` gives four triggers, including "calm enough to try". `explanation` lists questions to explore. The limitations give a do-not-say rule, when not to offer it, a sign to watch for and a stop rule. The item is a specific practice, not a repeat of the Stoicism framework.
9. Fit for Zeph: PASS — Zeph could offer "would it help to picture how this looks from a few years out, or from high above?" as an invitation, and knows when to hold back and when to stop.

## Failures to fix
None.

---

# Critique: view-from-above — re-run round 1 (2026-12-06, issue 02, practice fields)
Verdict: REVISE
Lint: PASS

`./kp lint view-from-above` passes. I checked all 25 claims against the ledger with a script: every id is green-lit, no DO NOT USE id is used (FC-019, 020, 021, 024, 040, 041 absent), `type` and `epistemic_status` match the ledger, and every cited source is one the ledger lists for that claim, with at least one `supports` each. All 31 sources are cited. Crossref confirms Hornsey 2018's author is Daniel Crimston (not Charlie, who is on Hornsey 2025) and Edwards et al. was issued online 2023-01-11, so both author/year choices are right. The hand-edited FC-023 (drops the diary and awe-walk numbers) and FC-029 are narrower than the ledger, apart from one dropped scope word in FC-029 (failure 3). The nulled excerpts (hornsey-2018, webb-2012 in FC-032, stoic-week in FC-038) are allowed; the rest are short quotes.

## Checklist
1. No overclaiming: PASS — no "causes" and no effect sizes. "Related techniques studied today suggest possible routes", "no study tests the exercise itself", the trying-to-control link is "a view, and no study tests it". FC-033 is written as contested on both sides (limitation 6). Stoic and Hadot views are worded as views.
2. Claims match the ledger: FAIL — all ids, kinds and statuses match, but FC-029 says a related study "raised weighing other people's views". The ledger says "considering other people's views in conflicts" (the outcome was wise reasoning about conflicts). Without "in conflicts" the claim is broader than the ledger.
3. Indicators: PASS — 5 everyday signs. Each is grounded in FC-001, FC-003 or FC-006, and none names the item. The scale-of-time-and-scene focus sets it apart from examining impressions and reappraisal well enough. Indicators 3–4 sit near catastrophising look-alikes, but limitation 4 draws the line.
4. No diagnosis: PASS — PTSD has been taken out of the fields, "trauma symptoms" stays inside a claim about studies, and "a match is a hypothesis" is there.
5. Plain English: FAIL — "preregistered replication" (FC-033) and "than controls" (FC-031) are unexplained study jargon, and "not haughtily" (obstacle 3) is a hard word. Everything else is glossed at first use: threat response, reappraisal tactics, meta-analysis, citizen of the cosmic city. No banned words.
6. Limitations: PASS — 7. Look-alikes are named (examining impressions, reappraisal, observer view, "this too shall pass", avoidance), the myth is corrected (FC-016), and "no controlled study, no dose tested" is there.
7. Kindness: PASS — "Zeph never says their worry is small", it is offered as an invitation, and there is no blame.
8. Operational: PASS — applicability gives the triggers, including "calm enough to try"; the explanation gives questions to explore; the limitations say what not to say and when to stop. The item is narrower than the Stoicism framework.
9. Fit for Zeph (practice): PASS — Zeph can suggest it with clear steps, and knows when to hold back.
10. Right type: PASS — something to try, so `practice`.
11. origins: n/a
12. reflection_questions: n/a
13. misreadings: n/a
14. steps: PASS — six steps a newcomer can follow without looking anything up. Each rests on Marcus as his view (FC-025) and Robertson (FC-026), never Robertson alone (the rise rests on 12.24, the effort to imagine on Davis/FC-007). "One modern teacher says" marks Robertson's view. There is no 0–10 rating. The ceiling view is one light minute. The time step is centuries and millennia, not a few years. All times are "about". Step 5 keeps "a real wrong or loss still matters".
15. dose: FAIL — `try_for` copies the ledger wording ("No dose for this practice has been tested… so no number of days or weeks can be given"), it rests on FC-022 (FC-023 is in the claims and limitation 5), and no diary or awe-walk schedule is used. But `how_long: "a few minutes"` doesn't match the steps, which add up to about 7 minutes (about 9 with the optional writing step). A person can't plan around two different lengths.
16. signs_its_working: PASS — six changes a person could say. The study-based ones are parallels per FC-029 and FC-030; "calmer and still does the one thing" is FC-025 as a view.
17. obstacles: PASS — six, each with an inside view and a concrete next step. FC-014 is allowed for the contempt obstacle by the ledger's Obstacles line. "Repeat it briefly when the worry returns" fits "when a worry looms large".
18. not_when: PASS — all seven ledger safety points are covered: crisis to the safety path (FC-038); already feels small or low (FC-031, never "harms"); real wrong (FC-032); still changeable (FC-033, contested); trauma or detached (FC-034); fresh grief (FC-037, "could add blame"); no end in sight (FC-036, "researchers caution, untested"). Each is a `limitation` claim, says what Zeph does instead and uses "may not suit"/"could".
19. Links: PASS — `targets: ["trying-to-control-the-uncontrollable"]` only, explained in the mechanism and limitation 6 as a Stoic view (FC-039) with FC-033 contested. social-comparison and personalisation are dropped.
20. No field of another type: PASS — no origins, reflection_questions or misreadings, and `content` is `{}`. No spin-off (awe walk, third-person diary, "fame is narrow", cosmic calendar) appears in a field Zeph reads. They appear only in source titles and in one claim limitation that calls it "the diary study", which is fine.

## Failures to fix
1. `version.dose.how_long`: "a few minutes" doesn't match the steps (about 7 minutes, 9 with writing) → say "about 7 minutes (about 9 with the optional writing step); this is the length of the steps, not a tested amount". Or trim the step times so they add up to what "a few minutes" means. Don't add a daily or weekly number.
2. Plain English: in FC-033's statement, "a preregistered replication" → "a replication planned and logged in advance" (or "a careful repeat study"); in FC-031's statement, "than controls" → "than people shown other videos"; in obstacle 3's `way_through`, "kindly, not haughtily" → "kindly, not looking down on it".
3. FC-029 `statement`: "raised weighing other people's views" → "raised weighing other people's views in conflicts", to match the ledger's scope (keep it under 300 characters; it is 289 now, so trim elsewhere, e.g. "a related distancing study" → "a distancing study").
