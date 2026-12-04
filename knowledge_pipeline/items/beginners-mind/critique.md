# Critique: beginners-mind — round 2
Verdict: PASS
Lint: PASS

All 8 round-1 failures are fixed. `./kp lint beginners-mind` passes. `./kp tier --audit beginners-mind` passes: 19 claims, 18 usable, 18 green-lit. It gives six WARN lines because openlibrary.org is not in tiers.yaml (see the note below). `./kp tier --dois beginners-mind` passes: 15 DOIs, none retracted. I re-read fact-check.md and item.json in full and re-ran every check.

## How each round-1 failure was fixed
1. `indicators[0]` now reads "about another talk with a partner, parent or boss, and wishes it could go differently". "Dreading" is gone, and the wish to look again keeps it in line with the "never as a reply to something they know or have lived" rule.
2. `indicators[1]` now reads "keeps trying the same fix… and says they see it exactly the way they always have". It is about how a familiar problem is seen (FC-003, FC-004: "filter of our beliefs… expectations"), not only about repeating an action. That fits beginner's mind better than Langer's research line.
3. The Langer limitation now uses FC-013's wording: a separate line of research that "ran alongside meditation-based mindfulness for over 30 years, with different goals, measures and methods". "Noticing new distinctions" and "without meditation" are gone.
4. The Greenberg evidence summary now says "showed less rigid problem solving on a water-jar puzzle", as the ledger does. The extra study detail is gone.
5. Plain English:
   - FC-010 scope: "only in the second were people put into groups by chance".
   - FC-012: "questionnaires of how curious someone generally is".
   - Lau summary: Decentering is glossed as "stepping back to see thoughts as passing events".
6. FC-015 now reads "Suzuki taught that what closes it is the self-satisfied sense of already knowing, not knowledge". It is 299 characters, under the 300 limit.
7. Kabat-Zinn is now cited by https://openlibrary.org/books/OL2205801M. I fetched that record: "Full catastrophe living: using the wisdom of your body and mind to face stress, pain, and illness", Delacorte Press, 1990, ISBN 0385298978. That matches the record (1990, Delacorte Press) and the updated ledger. The ledger's FC-002 Notes give the reason for the 1990 edition: the subtitle and "Seven attitudinal factors" in the copy that was read. The dead PRH URL is gone from both files.
8. `bishop-2004.publisher` is now "American Psychological Association", which matches Crossref.

## Source records (re-checked)
- **DOI sources:** all 9 match Crossref on author family names, in order, and on titles. Ishii differs only in the curly apostrophe. Years, volumes, issues and pages match.
- **Suzuki (cuke.com):** 1970, no publisher, "edition and page numbers not shown". This matches the ledger. The page itself gives "In Japan we have the phrase shoshin, which means 'beginner's mind'", so the definition's "(in Japanese, shoshin)" has a source and makes no claim about where the word comes from.
- **Kabat-Zinn:** 1990 Delacorte Press, as in item 7 above. The record says the edition of the reproduced chapter was not shown.

## Checklist
1. **No overclaiming: PASS.** The mechanism is "a proposal, not a tested finding" and ends "No study has tested beginner's mind itself". Adjacent research is always "Related research suggests". Greenberg is "One small Israeli paper", `emerging`, and its link to beginner's mind is "the authors' framing". Nothing says beginner's mind causes or improves anything. The Do-Not-Assert list is respected.
2. **Claims match the ledger: PASS.** There are 9 claims (FC-001, 003, 004, 008, 009, 010, 011, 012, 015), all green-lit, with `type` and `epistemic_status` copied. Each claim cites only sources the ledger lists for it, with `supports`. Every study detail is in the ledger: 12 vs 15, 27 vs 26, 8 sessions, waiting list, three standard deviations, eye movements. Teachers' views read "Suzuki taught…" or "Kabat-Zinn lists/suggests…".
3. **Indicators: PASS.** There are 5, in everyday words, and none uses the item's name. "Fresh eyes" in indicator 5 is a phrase the person might use, as the view-from-above critique allowed with "zoom out". Each is grounded in FC-003 or FC-004 (familiar people and problems, looking as if for the first time, the filter of expectations). Against the four look-alikes:
   - **Savouring and gratitude:** indicator 4's "whether it is pleasant or not" sets it apart. None of the others is about good moments.
   - **Langer's "mindfulness":** every indicator is about how a familiar thing is seen, and the meditative framing is kept.
   - **Openness:** each indicator is a moment-level stance about one familiar person or problem, not a general tendency.

   No indicator invites Zeph to discount what the person knows. Indicators 1, 3 and 5 each carry a wish for change, a sense of being stuck, or a request for a fresh look.
4. **No diagnosis: PASS.** There are no clinical labels and no "symptoms". "A match is a possibility to explore, never a fact about the person."
5. **Plain English: PASS.** MBSR, Einstellung, standard deviations, Decentering, intellectual humility and "by chance" groups are each explained where they appear. There are no banned words.
6. **Limitations: PASS.** There are 9 entries.
   - All three myths are corrected (FC-017, FC-018, FC-019).
   - The look-alikes are named: savouring, gratitude, Langer, openness, curiosity and intellectual humility.
   - The Zen context is there (FC-016).
   - Dōgen appears only as FC-019 allows, and nothing ties shoshin or Suzuki to the Bendōwa.
7. **Kindness: PASS.** It is "offered as an extra way of looking, not as a correction of what the person thinks".
8. **Operational: PASS.** Applicability gives four triggers and a stop rule. The explanation lists what to explore. Limitations 1 and 9 say what not to assume: the person may be right, a fixed view can be a fair reading of ongoing harm, and Zeph never uses this against a trusted expert, "least of all about safety, health or money". The item is narrower than the mindfulness framework.
9. **Fit for Zeph: PASS.** Zeph could offer "is there anything about her you haven't really looked at in a while?" as an invitation the person can turn down.

Notes, not failures:
- openlibrary.org is classified T4 in the ledger Notes (FC-002, 003, 004, 014, 015, 017), but it has not been added to tiers.yaml, as the source-tiering skill asks. The audit passes with WARN. The fact-checker or coordinator should add the domain so later items don't warn.
- "a partner, a child or a co-worker" (explanation) and "spouse, children or co-workers" (FC-003 summary) are book wording, slightly beyond the ledger's "familiar people". They are accurate to Kabat-Zinn's text.
- "Someone low in openness can still try it" goes slightly past FC-014. It is harmless, but Zeph should not say it to a person about themselves.

## Failures to fix
None.
