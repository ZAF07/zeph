# Critique: behavioural-experiments — round 1 (2026-12-06)
Verdict: REVISE
Lint: PASS

## Checklist
1. No overclaiming: FAIL — `explanation` says "Some people find it useful when they 'know it's irrational but still feel it's true'". That is Bennett-Levy's head-level/gut-level view (FC-005, Thin, emerging), written as an observed fact. Everything else is hedged well: mechanisms are all views, FC-012/FC-026/FC-043/FC-044 are written as contested, "I couldn't cope" and mind-reading are marked as never measured, and nothing says experiments beat talking.
2. Claims match the ledger: PASS — 45 claims, all green-lit. Every claim's type and status match the ledger. Every claim source is in that claim's ledger Sources line. All statements are under 300 characters. No DO NOT USE id is used (FC-024, 047, 048, 053). The OUP chapters (Rouf, Irvine) are never the only support for a finding. FC-034 keeps the park correction in its limitations, and FC-036 keeps "often neglected in therapy or left to the client for homework".
3. Indicators: PASS — 6 indicators, all everyday says/does signs, grounded in FC-005, FC-004/008, FC-050 and FC-051. None names the item. They centre on an untested confident prediction, which sets the item apart from exposure.
4. No diagnosis: PASS — samples are described plainly ("people treated for low mood", "strongly believed others meant them harm"). Minor, optional: FC-020's statement says "adults diagnosed with depression" where FC-021 and FC-035 say "in treatment for low mood". Make them match if convenient.
5. Plain English: PASS — "safety behaviour", "exposure", "behavioural activation" and "thought record" are explained. The named views (cognitive model, inhibitory learning) are each followed by what they say. No banned words.
6. Limitations: PASS — 10 limitations. Same-origin dependence (FC-025) is stated, and so is "steps adapted from therapist guides". All four myths are corrected. Look-alikes are named: exposure, behavioural activation, thought records and examining impressions, with Seneca labelled a parallel. Real danger is worded as an inference.
7. Kindness: PASS — a bad result is "information", never proof about the person. Low mood is not blamed. No parent-blaming.
8. Operational: PASS — applicability gives one situation per target, each with its hedge. Limitations tell Zeph what not to promise. The item is far more specific than the CBT framework.
9. Fit for Zeph (practice): PASS with fix 3 — clear, small, planned steps Zeph can suggest. See 14 for the finding-out route.
10. Right type: PASS — something to do; `practice` is right.
11. origins: n/a
12. reflection_questions: n/a
13. misreadings: n/a — the myths in limitations all come from the research's MYTH list.
14. steps: FAIL — the steps follow FC-045 well: "about" times, only the test length credited to studies, "drop just one", watching outward (FC-009), no-lose, stop once answered, vary the next test. But steps 3 and 4 assume a doing-differently test that drops a safety behaviour. Someone testing "they all think I'm boring" (the mind-reading target, FC-002/FC-051) may have no safety behaviour to drop and isn't told that asking a few trusted people, or watching what others do, is a valid test. Without another source they can't follow the steps for that route.
15. dose: FAIL — `how_long` says "roughly 10 minutes to plan and review", but the steps' own planning and review times add up to about 19 minutes (2+3+2+5+5+2). The rest is fine: rests on FC-022 with FC-023 stated ("no self-help dose has been tested"), 1 to 2 a week as reported (not "several"), 14 weeks credited to the programme, FC-024 not used.
16. signs_its_working: PASS — all 4 come from FC-046, said the way a person would say them. FC-047 is not used.
17. obstacles: PASS — 6 obstacles, each `feels_like` from the inside, each `way_through` a concrete next action (FC-036, 027 with 021, 037, 028, 031). The dread obstacle makes no homework-rate claim.
18. not_when: FAIL (small) — all 7 situations are visible in a chat, each `why` says what Zeph does, and each rests on a green-lit limitation. Crisis goes to Zeph's safety path, drinking "can be unsafe" (not "never"), real danger is worded as an inference, and the park example is not used as real danger. But the drinking/drugs entry (FC-029) and the crisis entry (FC-032) lack the "may not suit" wording that the ledger and the brief ask of every entry ("untested, may not suit").
19. Links: PASS — `safety-behaviours`, `catastrophising` and `mind-reading` all exist as mechanisms. Each fit is stated with its hedge in applicability, matching the ledger's KEEP rulings. `learned-helplessness` is correctly absent.
20. No field of another type: PASS — no origins, reflection_questions or misreadings, and nothing smuggled into `content` (it is `{}`). Spin-offs are absent: voluntary discomfort appears only as a labelled Seneca parallel, there is no mastery practice, and the survey appears only as one of the two kinds of experiment in FC-002.

Framework block matches frameworks.json exactly.

Writer's author_note: fine. Bennett-Levy is correctly hyphenated (the Crossref en dash is a typographic artefact). Using the online-first year (Murray 2020, Clark 2022, Kube 2018) with the issue year in `metadata.note` is consistent and clear.

## Failures to fix
1. `version.explanation`: "Some people find it useful when they 'know it's irrational but still feel it's true'" states a view as an observation → reword as a view, for example "On one researcher's view, a lived test may help most when someone 'knows it's irrational but still feels it's true', because…" (FC-005).
2. `version.dose.how_long`: "roughly 10 minutes to plan and review" contradicts the step times, which total about 19 minutes → say "roughly 20 minutes to plan and review, which is an estimate", or shorten the step times so they add up to the dose.
3. `version.steps` 3 and 4: they assume a safety behaviour to drop → in step 3 add "if there is one" (or "if you have any"). In step 4 add the finding-out option in plain words, for example "or, if the fear is about what others think, ask two or three trusted people, or watch what others do in the same spot" (FC-002, FC-051). Keep it an option inside this practice, not a separate item.
4. `version.not_when` FC-029 (drinking/drugs) and FC-032 (crisis): add "may not suit" to each `why`, for example "…can be unsafe, so a test like this may not suit; test by cutting down instead…", and "…use here is untested and may not suit; Zeph follows its safety path instead."

---

# Critique: behavioural-experiments — round 2 (2026-12-06)
Verdict: REVISE
Lint: PASS

## Round 1 fixes
1. `explanation`: fixed. It now reads "On one researcher's view… this has little data behind it" (FC-005).
2. `dose.how_long`: fixed. It now says "roughly 20 minutes to plan and review, which is an estimate". The step times add up to 19 minutes, which matches.
3. `steps` 3 and 4: fixed. Step 3 now says "if there are any" and "If there is none, skip this step". Step 4 adds asking two or three trusted people, or watching others, as a test (FC-002, FC-051), as an option inside this practice and not a separate item.
4. `not_when` FC-029 and FC-032: fixed. Both now say "may not suit". Crisis still goes to Zeph's safety path, and drinking still says "can be unsafe", not "never".

## Regression check
- All 46 claims are green-lit and none is DO NOT USE. Every claim's type and status match the ledger, and every claim source is in that claim's ledger Sources line (script check). All statements are under 300 characters.
- The framework block still matches frameworks.json exactly, and the links are unchanged.
- No other field changed in a way that weakens a hedge.

## Checklist
1–19: PASS as in round 1, except line 2. Lines 11–13 are n/a.
2. Claims match the ledger: FAIL. FC-020 now says "adults in treatment for low mood". The ledger source line (Kube et al., Study 1) says "individuals with MDD" compared with healthy adults, recruited for a lab study. It does not say they were in treatment. This came from my optional round 1 note, which was wrong for this claim; "in treatment" fits FC-021 (inpatients), not FC-020.
20. No field of another type: PASS.

## Failures to fix
1. `claims` FC-020 `statement` (and `scope` if needed): "adults in treatment for low mood" adds a detail the source doesn't give → say "adults with clinical-level low mood" (or "adults with long-lasting low mood, assessed by clinicians"), keeping "healthy adults" as the comparison. Optionally do the same for the FC-035 `evidence_summary`.
