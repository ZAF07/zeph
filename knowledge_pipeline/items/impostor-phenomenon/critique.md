# Critique: impostor-phenomenon — round 1 (back-fill 2026-12-06)
Verdict: PASS
Lint: PASS

`./kp lint impostor-phenomenon` gives PASS with one WARN: `sources[levy-2024]: Year 2024 differs from Crossref's 2022.` This is acceptable. The research (S38) and ledger cite Levy as Inquiry 67(9), 3420–3435, the 2024 issue, which first came out online in 2022. Using the year of the print issue is normal practice and matches how this item cites Yaffe 2023 (online 2022) and how the research cites Gadsby (2022; online 2021). The DOI is the one printed on the version of record, and the second Crossref record (10.1080/0020174x.2021.1986287) is rightly not used. `./kp tier --audit` gives PASS (34 claims, 30 usable, 30 green-lit). Its only WARN is about FC-019, an old claim marked DO NOT USE that the item does not cite.

This back-fill added origins FC-025 (psychology) and FC-028 to FC-031 (philosophy), claims FC-025, FC-028 to FC-031 and FC-034, a new philosophy limitation, an edited FC-027 limitation and four sources (Hawley, Paul, Slank, Levy). I audited the whole item again.

## Checklist
1. No overclaiming: PASS — The definition, explanation and mechanism are unchanged and still hedged ("clinicians describe", "has not been tested as a whole"). Every philosophy origin is framed as "some philosophers argue" or "on one philosopher's account" and uses "can". None says "causes". FC-015, the contested claim, is written as a debate in limitation 7.
2. Claims match the ledger: PASS — Type and status match the ledger for all 17 claims: FC-025 is emerging (Thin), FC-028 to FC-031 are theoretical, FC-027 and FC-034 are supported. Each new statement is the same as the ledger's or weaker. FC-028 drops "acting the part". FC-030 drops "can make self-doubt reasonable even when it is wrong", which also keeps Zeph from ruling on the doubt. Each claim cites only sources the ledger lists for that claim, and each has at least one `supports`. Slank's locators say the dissertation chapter was the version read, as the ledger notes.
3. Indicators: PASS — The 6 indicators are unchanged. Each is something a person says or does, in everyday words, grounded in FC-001, FC-005 and FC-007. None names the item. "Credits the good result to luck or overwork" and "waves away praise… saying they just fooled people" tell it apart from low self-esteem and perfectionism.
4. No diagnosis: PASS — The item says "not a disorder or a diagnosis" and "never tell someone they 'have impostor syndrome'". The word "symptom" does not appear. The new text adds no labels.
5. Plain English: PASS — The new origins and limitation are in plain words. "Fake it till you make it" is explained in the same sentence ("acting more capable than you yet feel while you grow into it"). No banned words appear in the item's own text. "Salient" appears only inside a verbatim source quote.
6. Limitations: PASS — There are 12. Look-alikes are named: low self-esteem, neuroticism, perfectionism, comparing yourself with others, and accurate doubt when new. Three myths are corrected. The family limitation (FC-027) travels with the psychology origins and the new philosophy limitation (FC-034) travels with the philosophy origins, as the ledger requires.
7. Kindness: PASS — No origin blames a parent, teacher, employer or the person. FC-023 and FC-025 say outright "never a cause or a reason to blame". FC-029 and FC-030 describe settings and signals, never a named person.
8. Operational: PASS — `applicability` gives concrete triggers. `explanation` lists what to explore. `limitations` say what not to assume: a real skill gap, no figures for how common it is, person versus setting, no blaming a parent, philosophy offered as a view and not as research, and never ruling on the doubt. The item is narrower than the interpersonal-psychology framework.
9. Fit for Zeph (construct): PASS — Zeph can offer one gentle "maybe this is why", for example that success gets put down to luck and so never counts as proof. The origins now give Reflect routes from both angles, each with its hedge built in.
10. Right type: PASS — `construct`: a lasting pattern measured as something people have more or less of.
11. origins: PASS — All 7 rest on green-lit `finding` claims about how the feeling forms or deepens. FC-023: memories of parents, with the recall caveat and "never a cause". FC-024: a step up into a tougher setting, with "for many people the feelings were already there". FC-025: placed last of the psychology routes and worded softly ("for some people", "the link is weak"), as the ledger asks. FC-028 to FC-031 are each framed as "some philosophers argue" or "on one philosopher's account", use "can" or "more likely", and stay within their claims. FC-028 keeps "can look as if you are the only one finding it hard". FC-029 keeps "can deepen", and both its parts (hard work feels like lacking talent, hidden effort) are in the claim. FC-031 keeps "for example because something makes them self-conscious" and leaves out Levy's group-based triggers. FC-030 describes only remarks from others ("you only got your place through luck or an unfair boost"), never suggests the person got in that way, and never mentions affirmative action or quotas (grep: none in the item). No origin ties the feeling to gender, ethnicity or class. FC-032, the group route, is rightly left out. The item never says "your doubt is a thinking error" or "your doubt is right". The "signals can mislead" wording in FC-030 is what the Do-Not-Assert list allows. Minor point, not a failure: in FC-024, "a hard school" stands for a medical school and could be read as a secondary school. "A demanding course or school" would be closer, but it stays within the claim.
12. reflection_questions: n/a — construct.
13. misreadings: n/a — construct.
14. steps: n/a — construct.
15. dose: n/a — construct.
16. signs_its_working: n/a — construct.
17. obstacles: n/a — construct.
18. not_when: n/a — construct.
19. Links: PASS — It is a construct, so `"links": {}` is correct.
20. No field of another type: PASS — `content` is `{}`. No concept or practice fields are hidden in another field.

## Failures to fix
None.
