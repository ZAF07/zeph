# Critique: equanimity — round 2
Verdict: PASS
Lint: PASS

`./kp lint equanimity` passes. `./kp tier --audit equanimity` passes with one WARN: FC-006 rests on same-origin sources, which the claim already says ("The two papers are from the same lab"). All nine round 1 failures are fixed:
1. The Rogers and Juneau authors now match Crossref.
2. The "ignores faults and virtues" quote marks are gone.
3. The `definition` now says "in the Buddhist divine abidings", and `limitations[3]` adds the hedged FC-003 balance sense, kept apart from the psychology sense.
4. The FC-007 scope now reads "no study cited tests it".
5. The components now name the ES-16 and say another questionnaire splits equanimity differently.
6. `limitations[1]` now describes emotional suppression correctly (hiding the outward signs) and drops "close to the opposite".
7. Indicator 4 now says the reaching "pulls them away from what they actually want to be doing".
8. Indicator 5 now leads with not being able to let the feeling be there.
9. The Visuddhimagga, Anālayo and "non-judgment" are explained where they appear.

A full re-audit found no new failures.

Source checks, rerun this round:
- **Crossref (all six DOIs):** titles and every author name match. Rogers is "Holly T."; Juneau, Trives and Shankland are spelled as Crossref gives them. No source is retracted or updated.
- **SuttaCentral:** AN 5.166 is "Nirodhasutta" / "Cessation", 2018. MN 7 and MN 62 are 2018. The excerpts match the segments word for word. "Vatthūpama Sutta" follows the house convention of using traditional sutta names.
- **No shared suttas:** neither non-attachment nor impermanence cites these suttas, so no URL needs to be identical.
- **Nyanaponika:** Wheel No. 6, BPS 1993, and both quotes appear on the page.

## Checklist
1. No overclaiming: PASS
   - Buddhist teachings are credited to the texts and the commentary, and called "the tradition's account, not a tested effect".
   - The decoupling model is "one research group suggests", with its partial support (FC-006, FC-012). FC-007 is "proposed, as an idea still to be tested".
   - No causal claims about well-being. The FC-014 cortisol and loneliness results are left out.
   - The definition no longer makes fairness toward beings the only Buddhist meaning.
   - FC-021 (the unsourced non-attachment boundary) and FC-022 (Stoicism) are absent. The only non-attachment line is the allowed description of the two items, plus the .71 overlap.
2. Claims match the ledger: PASS
   - There are 10 claims, all green-lit. Kind and epistemic status are copied exactly.
   - Every evidence source is one the ledger lists for that claim, and each claim has at least one `supports`.
   - Statements are no stronger than the ledger. FC-004's "is" is covered by its "proposed definition" limitation.
   - The scopes stay inside the ledger. FC-010 credits "look on with equanimity" to Anālayo and "just watch" to Sujato.
3. Indicators: PASS — there are 7, each something a person says or does, in everyday words, with no jargon and none naming the item. Each fits this item better than non-attachment, impermanence or emotional suppression:
   - **1 (act the moment a feeling hits):** the ES-16 item; not about outcomes, change or hiding.
   - **2 (one comment makes or wrecks the week):** praise and blame (FC-023, which the ledger allows for everyday signs).
   - **3 (can't help reacting to rudeness):** automatic reacting (FC-006).
   - **4 (reaching for something pleasant, away from what they want):** wanting follows comfort rather than values (FC-006, FC-013, FC-015 hedonic independence). Equanimity-specific, not a grip on an outcome.
   - **5 (can't let a body discomfort just be there):** the acceptance part (FC-006, ES-16). It no longer echoes impermanence's "it will last forever".
   - **6 (asks how to stay steady without going cold):** FC-008 and FC-009; unique to this item.
   - **7 (let a strong feeling be, and it eased):** FC-009, as something the person reports, not a promise.
4. No diagnosis: PASS — no clinical labels and no "symptoms". "Low mood" and "exhaustion" are offered only as other possible readings of numbness.
5. Plain English: PASS — no banned words. Upekkhā, the divine abidings/brahmavihāras, the Visuddhimagga, Anālayo, decoupling, near enemy, neutral feeling tone, the .71 correlation and non-judgment are each explained where they appear.
6. Limitations: PASS — there are 8. They cover:
   - all three myths, corrected (FC-018; FC-019 kept to the psychology sense; FC-020)
   - apathy and numbness, never treated as equanimity
   - AN 5.166 and "never standing by while someone is harmed"
   - the two senses kept apart, with the balance sense hedged
   - the young evidence, without figures beyond the ledger
   - overlap with non-attachment, impermanence (the hedged AN 8.6 pointer) and emotional suppression
   - the writer's caution, labelled as not a sourced claim and backed by the FC-002 Notes
   - "a match is a hypothesis"
7. Kindness: PASS — "Being shaken by praise, criticism or a strong feeling is ordinary, not a flaw to fix"; "never an instruction to 'stay calm' or to care less".
8. Operational: PASS
   - `applicability` gives clear triggers, the rule to hear feelings first, and clear "not when" exclusions (ongoing harm, numbness).
   - `explanation` gives concrete things to explore in both senses.
   - Components are scoped to one scale and one model.
   - The item is narrower than the mindfulness framework.
9. Fit for Zeph: PASS — Zeph could offer "maybe the hard part isn't the feeling itself but how fast it tells you to act", and knows when not to.

## Failures to fix
None.

Optional, not a failure: `limitations[3]` uses "One scholar also notes" twice in a row; the second could read "He also notes…".
