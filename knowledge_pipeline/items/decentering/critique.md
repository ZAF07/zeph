# Critique: decentering — round 1 (2026-12-06)
Verdict: REVISE
Lint: PASS

## Checklist
1. No overclaiming: FAIL — limitations[7] opens "Not the reason mindfulness courses work", but FC-016 says this is *not settled*, which is not the same as "not the reason". It also says "the effect running through it" when the 33-trial figure pools decentering with mindful attention and acceptance. Separately, the definition says ACT calls it "the same skill", where FC-002 says "the matching skill" (and FC-003/FC-021 treat the names as overlapping, not identical). Everything else is hedged well: the lab evidence (students, harsh statements about yourself, minutes later; Tyndall small, emerging), step 2 never promising a thought will feel less true (FC-011/FC-047), Contested shown on both sides (FC-012), the null chatbot trial flagged as important for Zeph, and the three links marked as "by the idea only" or "may help step back from".
2. Claims match the ledger: FAIL — all 53 claim ids are green-lit, and kind, status and every cited source match this ledger for that claim (checked by script: the 30 copied sources are all in this ledger under their claim). The trimmed FC-036 (self-distancing wording removed) is narrower but keeps the meaning, so it is fine. One problem: FC-039 says "In two chocolate studies…" but cites only one chocolate study (Jenkins & Tapper 2014; Hendershot 2011 is about urge surfing). The ledger's third source, the one with no author or title, is the second chocolate study.
3. Indicators: FAIL — there are 7, in everyday words, none naming the item, and together they set it apart from cognitive-reappraisal ("I know it's not true, but I can't shake it", "keeps arguing back"). Only the two Donati-confirmed CFQ items are used for CFQ wording (FC-051). But indicators[6], "is hard on themselves just for having a certain thought, saying 'I shouldn't even think this'", is the uncleared CFQ item "I get upset with myself for having certain thoughts" (FC-052, DO NOT USE) in new words, and no green-lit claim makes it a sign. FC-029 and FC-046 back the *obstacle* of judging yourself, not a sign that the practice fits.
4. No diagnosis: PASS — no labels about the person. Diagnostic terms show up only where studies are described: FC-015's statement ("38 people with clinical anxiety") and FC-019's ("people recovering from depression"), the scopes of FC-005, FC-014 and FC-027, and evidence summaries and excerpts (FC-019, 025, 026, 027). None reach definition, explanation, applicability, indicators, steps, signs, obstacles or not_when. No parent-blaming.
5. Plain English: FAIL (minor) — limitations[0] uses "non-clinical adults" without explaining it. MBCT, ACT and defusion are explained at first use in every field that uses them. No banned words. All claims are under 300 characters.
6. Limitations: PASS — 11 entries. Look-alikes point to the approved items (cognitive-reappraisal, examining-impressions, view-from-above, urge-surfing, breathing-space) without repeating them. Myths are corrected. The "real unfairness" caution (FC-049) is absent, as required. (The wording of two myths is under line 13 / Failure 5.)
7. Kindness: PASS — nothing judging. Getting carried off is framed as normal, and real problems are respected.
8. Operational: PASS — applicability says when to use it and how far the evidence goes. The explanation gives questions to explore. Limitations say what not to assume (not lasting change, not a programme, not a way to talk someone out of a real worry). The item is narrower than the mindfulness framework.
9. Fit for Zeph (practice): PASS — Zeph can suggest it lightly, with clear steps and optional parts, and the chatbot limitation tells it to offer the practice as something to try, not a programme.
10. Right type: PASS — practice.
11. origins: n/a
12. reflection_questions: n/a
13. misreadings: n/a as a field. Note for the myths inside limitations: limitations[4] (FC-045) and limitations[6] (FC-046) say "Often believed", but the research and ledger trace these beliefs only to wording ("the MBCT slogan taken alone"; "words like 'detached' and 'distance'"), not to people found holding them. "It can sound like…" is the honest wording. FC-044, FC-047 and FC-048 name where the belief is held, so they are fine.
14. steps: PASS — 7 steps, each with what to do, how long and what to notice. Leaves on a stream and word repetition are explained, the optional parts are marked, the 30 seconds at about once a second matches FC-008, step 2 says "it may not feel any less true", and step 7 keeps the truth decision with the person (FC-022, FC-005).
15. dose: PASS — on FC-033, worded "studies used…; no best length/number/… has been tested". It uses "one study sent a daily reminder" and never "practise daily". "Each time a sticky thought shows up" is backed by the FC-033 Notes. The 40-minute figure appears nowhere outside FC-034 (whole course only). FC-034, FC-020 and FC-013 sit alongside it in limitations.
16. signs_its_working: PASS — changes a person could notice and say. Questionnaire wording comes only from FC-051 (EQ "separate myself" / "wider perspective", which Bernstein's evidence summary lists). Sign 1 keeps "may or may not feel less true".
17. obstacles: PASS — 7 obstacles, matching the Green-Light map. Each feels_like is from the inside, and each way_through is something to do.
18. not_when: PASS — all five ledger safety points are covered with the right ids: crisis → safety path (FC-025); voices or losing touch with reality (FC-026); real danger "still up to them to decide whether it is true" (FC-022); numb or unreal (FC-023); flashbacks (FC-024). They say "may not suit" (crisis goes straight to the safety path), never "harms". Each is visible in a chat and tells Zeph what to do instead.
19. Links: PASS — targets rumination, catastrophising and emotional-reasoning, each hedged in applicability as the brief decided (with the real-danger check for catastrophising). intolerance-of-uncertainty is absent.
20. No field of another type: PASS — no origins, reflection_questions or misreadings, and nothing moved into content (`{}`). Spin-offs are absent (self-distancing, detached mindfulness / worry postponement, early-warning-signs plan, not-self concept). The SN 22.59 quote appears only as the FC-028 labelled parallel. Framework block matches frameworks.json, and identity (decentering, Decentering, practice, mindfulness) matches knowledge_base.yaml. Buddhist readings are worded as views (Bodhi on MN 10, Siderits on SN 22.59, Teasdale labelled as the MBCT co-founder's reading).

## Failures to fix
1. version.limitations[7]: overclaims FC-016 → open with "Not shown to be the reason mindfulness courses work" (or "Whether it is the reason … is not settled"), and say "across 33 trials the pooled effect through decentering and similar processes (mindful attention, acceptance) was small, and showed up only in same-time analyses, not in ones that track change over time".
2. version.definition: "calls the same skill" → "calls the matching skill" (FC-002).
3. version.indicators[6] ("I shouldn't even think this"): this is uncleared CFQ content (FC-052) with no green-lit claim behind it as a sign → delete it. Six indicators remain.
4. claims FC-039: the statement says "two chocolate studies" but only one is cited → add the ledger's third source as `supports`. It is Lacaille, Ly, Zacchia, Bourkas, Glaser & Knäuper (2014), "The effects of three mindfulness skills on chocolate cravings", Appetite 76, 101–112, doi 10.1016/j.appet.2014.01.072 (metadata is in items/urge-surfing/research.md S13), with excerpt "disidentification emerged as the most efficacious mindfulness skill". Or reword the statement to one study.
5. version.limitations[4] and [6] (FC-045, FC-046): "Often believed" rests only on how the slogan and the word "distance" can be read → start with "It can sound like…" (weaker than the ledger, which is allowed).
6. version.limitations[0]: "non-clinical adults" → "adults not in treatment for mental health problems" (plain English).

---

# Critique: decentering — round 2 (2026-12-06)
Verdict: REVISE
Lint: PASS (`./kp lint decentering`: PASS)

All six round 1 fixes are in and correct. One leftover plain-English slip of the same kind as round 1's Failure 6 remains in two claim statements; round 1 missed it there.

## Checklist
1. No overclaiming: PASS — limitations[7] now opens "Not shown to be the reason mindfulness courses work" and says "the pooled effect through decentering and similar processes (mindful attention, acceptance) was small, and showed up only in same-time analyses". That matches FC-016 ("not settled", pooled with similar processes). The definition now says "calls the matching skill 'cognitive defusion'", matching FC-002. The rest is unchanged and still hedged (lab scope, the prefix test, Contested shown both ways, the chatbot null result, links "by the idea only").
2. Claims match the ledger: PASS — FC-039 now reads "In one chocolate study, seeing craving thoughts as just thoughts cut eating more than an acceptance strategy did", scope "One small chocolate-craving study.", citing Jenkins & Tapper 2014 ("defusion group ate less chocolate; acceptance did not"). That is narrower than the ledger's "two chocolate studies" and keeps its meaning, which is allowed. Kind (definition) and status (supported) still match. No other claim changed.
3. Indicators: PASS — the uncleared CFQ-style indicator ("I shouldn't even think this") is gone. Six remain, all everyday, none naming the item, each tied to a green-lit claim, and together still set apart from cognitive-reappraisal ("I know it's not true, but I can't shake it"; "keeps arguing back"). The "judging yourself" idea stays only as an obstacle, where FC-029/FC-046 put it.
4. No diagnosis: PASS — unchanged. Clinical terms appear only where studies are described (for example FC-015's sample), never about the person.
5. Plain English: FAIL (minor) — limitations[0] is fixed ("adults not in treatment for mental health problems"). But two claim statements, which are things Zeph may say, still use "non-clinical" without explaining it: FC-020 ("with non-clinical, often student, adults") and FC-025 ("lab studies used non-clinical adults"). Scopes and evidence summaries using the term are Zeph-facing notes and are fine. No banned words. All claims under 300 characters.
6. Limitations: PASS — 11 entries; look-alikes and myths as in round 1. limitations[4] and [6] now start "It can sound like:", which is weaker than the ledger and true to the research. limitations[2], [3] and [5] keep "Often believed", which round 1 cleared (FC-044, FC-047, FC-048 say where the belief is held).
7. Kindness: PASS — unchanged.
8. Operational: PASS — unchanged; applicability, explanation and limitations still tell Zeph when to use it, what to explore and what not to assume.
9. Fit for Zeph (practice): PASS — unchanged.
10. Right type: PASS — practice.
11. origins: n/a
12. reflection_questions: n/a
13. misreadings: n/a (the wording of the myths in limitations is now fixed; see line 6)
14. steps: PASS — unchanged; 7 steps anyone can follow.
15. dose: PASS — unchanged; on FC-033, with no best dose claimed.
16. signs_its_working: PASS — unchanged.
17. obstacles: PASS — unchanged.
18. not_when: PASS — unchanged; all five ledger safety points covered (FC-025, FC-026, FC-022, FC-023, FC-024).
19. Links: PASS — unchanged (rumination, catastrophising, emotional-reasoning, each hedged).
20. No field of another type: PASS — none present; content is `{}`; nothing moved to get past lint. FC-039 was reworded, not given a new source, so no unlisted source entered.

## Failures to fix
1. claims FC-020 and FC-025, `statement`: "non-clinical" is unexplained jargon in text Zeph may say → use the same words as limitations[0]. FC-020: "…from one lab session with adults not in treatment for mental health problems, often students, …" (or the shorter "adults not in treatment"). FC-025: "…and lab studies used adults not in treatment." Keep each under 300 characters (FC-025 is now 280, so the short form fits; recheck with lint).

---

# Critique: decentering — round 3 (2026-12-06)
Verdict: PASS
Lint: PASS (`./kp lint decentering`: PASS)

## Checklist
1. No overclaiming: PASS — unchanged from round 2.
2. Claims match the ledger: PASS — FC-020 and FC-025 keep the ledger's meaning ("non-clinical" becomes "adults not in treatment"); kind, status and sources unchanged.
3. Indicators: PASS — unchanged.
4. No diagnosis: PASS — unchanged.
5. Plain English: PASS — FC-020 now says "with adults not in treatment, often students" (265 chars) and FC-025 says "lab studies used adults not in treatment" (284 chars). "non-clinical" no longer appears in any version field or claim statement. Both are under 300 characters.
6. Limitations: PASS — unchanged.
7. Kindness: PASS — unchanged.
8. Operational: PASS — unchanged.
9. Fit for Zeph (practice): PASS — unchanged.
10. Right type: PASS — practice.
11. origins: n/a
12. reflection_questions: n/a
13. misreadings: n/a
14. steps: PASS — unchanged.
15. dose: PASS — unchanged.
16. signs_its_working: PASS — unchanged.
17. obstacles: PASS — unchanged.
18. not_when: PASS — unchanged; FC-025 still gives the crisis safety path.
19. Links: PASS — unchanged.
20. No field of another type: PASS — unchanged.

## Failures to fix
None.
