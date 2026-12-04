# Critique: impostor-phenomenon — round 2
Verdict: PASS
Lint: PASS

All six round-1 failures are fixed:
1. There are now 8 claims (FC-001, 002, 005, 007, 015, 017, 021, 022) and 14 sources. The 12 claims I named were dropped. The 7 sources left uncited are gone: Tewfik, Yip & Martin, Leary, Ferrari & Thompson, Price, Neureiter & Traut-Mattausch, Para and Fassl. Every remaining source is cited by at least one kept claim. The version text that rested on dropped claims is reworked:
   - The exam-study and self-presentation sentences are out of `mechanism`.
   - `explanation` now says "students and working adults".
   - Limitations 3, 4, 8 and 9 are plain guidance.
   - The self-presentation limitation is deleted.
   - The last limitation is trimmed.
   The 70% and only-women myth lines (limitations 8 and 9) still state their corrections, but both are green-lit in the ledger as "limitation only" (FC-011, FC-013). Item-craft asks for myths to be corrected in `limitations`, so this is right.
2. `mechanism` now ends "In this account, the short-term gain is relief; the cost is that success is not counted as evidence…", with no "lower expectations". `explanation` sentence 2 now opens "Clinicians describe success bringing relief…".
3. Limitation 4 now reads "Comparing oneself with others is not the same thing; comparing alone does not mean someone feels like a fraud". It no longer says anything about cause.
4. Indicator 3 now reads "waves away praise for a clear win, like a top mark or a promotion, saying they just fooled people". It rests on FC-001 (Clance's "fooled anyone") and no longer fits plain low self-esteem.
5. FC-017 explains "neuroticism" and "low mood (depression)" in the statement itself. The Bernard summary explains neuroticism too. The Cokley summary now says "more closely linked to". "Cutoff", "d", "postdocs" and "self-efficacy" left with the dropped claims. "Predictors" survives only in Cokley's verbatim `source_excerpt` and a source title, the same allowance as anxious-attachment round 2.
6. `applicability[3]` now needs someone "who has done well in a team or field" and says "some researchers think the setting can be part of the story".

FC-017's clause "though not their bigger drop after a felt failure" moved into that claim's `limitations` to stay under 300 characters. The claim still says everything the ledger statement says, so the meaning is unchanged. The ruled-out Tewfik FC-019 paper is not cited, and its content does not appear. Tewfik, Yip & Martin left with FC-003, so the round-1 year slip goes with it. The DOIs are the same as round 1, which I checked by hand on Crossref then: titles and authors match. `./kp tier --dois impostor-phenomenon` gives PASS again this round.

## Checklist
1. No overclaiming: PASS — `definition` follows FC-001, FC-002 and FC-017. In `mechanism`, the cycle is "clinical theory and has not been tested as a whole" (FC-005), the gain and cost sit "in this account", and the only finding is FC-007, stated as one study using made-up stories. `explanation` gives the relief point to clinicians. The one Contested claim (FC-015) and limitation 7 are written as debated. There is no "causes" or "leads to". Every Do-Not-Assert line is respected: no prevalence figure, no "upside", no treatment claim, no "just for show", no cycle-as-finding.
2. Claims match the ledger: PASS — all 8 ids are green-lit. `type` and `epistemic_status` match the ledger's Kind and status. Each claim cites only sources the ledger lists for it, with at least one `supports`. No statement is stronger than its ledger entry. FC-005, FC-007, FC-015 and FC-022 carry their hedges. Scopes add no country, sample type or size beyond the ledger. FC-007's "164 undergraduates" and FC-015's "240 ethnic minority college students" are both in the ledger. 8 claims is one over the target, and each one backs a field Zeph acts on.
3. Indicators: PASS — there are 6, each something a person says or does, in everyday words, with no jargon and no item name. Grounding: 1, 2 and 3 in FC-001; 4 in FC-005 and FC-007; 5 in FC-001 ("sheer hard work") and FC-005; 6 in FC-007. Against look-alikes, each ties the doubt to past success or to fear of exposure:
   - Low self-esteem: none is a general low view of oneself.
   - A real skill gap or being new: none applies to someone without a track record.
   - Perfectionism: indicator 5 adds crediting the result to overwork or luck.
   - Social comparison: none is about comparing with others.
4. No diagnosis: PASS — no labels, no "symptoms", no "patients". Limitation 1 says it is not a disorder or diagnosis, and that Zeph should never say someone "has impostor syndrome" or is "an impostor".
5. Plain English: PASS — no banned words, "patient" or "client" in item text. Vignettes, neuroticism, perfectionism and low self-esteem are each explained where they appear.
6. Limitations: PASS — there are 10. Low self-esteem and neuroticism, perfectionism, social comparison, and being new or having a real gap are each named and told apart. The three myths are corrected: feeling it proves competence, 70%, and only women. The person-versus-setting debate and the "a match is a possibility, never a fact" line are there.
7. Kindness: PASS — success "feels borrowed" from the inside. There is no blame, and the item warns against both "all in your head" and "just impostor syndrome".
8. Operational: PASS — `applicability` gives four specific triggers, and each needs past success. `explanation` lists four things to explore. `limitations` says what not to assume. The item is narrower than the interpersonal-psychology framework and does not repeat it.
9. Fit for Zeph: PASS — Zeph could offer one gentle "maybe it feels like luck because the success hasn't been allowed to count as yours yet; what would you accept as proof you earned it?" without labelling anyone.

## Failures to fix
None.
