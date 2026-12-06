# Critique: personalisation — round 2 (re-run 2026-12-06)
Verdict: PASS
Lint: PASS

## Checklist
1. No overclaiming: PASS — round 1's fault is fixed. `limitations[0]` now says "No study we know of has followed this habit from childhood", which matches FC-021 ("no study was found") and its weakest link (rests on what searches did not find). It also carries FC-021's own caveat: "This doesn't mean childhood plays no part; it means no one has shown how." The rest of the sentence (one-to-two-year follow-up, not tested into adult life, never guess origins) is unchanged and within FC-021. Everything else holds as in round 1: the Nietzsche sentence in `mechanism` is "Nietzsche argued… on his view", gives cost with gain, and ends "This is an untested idea, not a finding". The research findings are labelled as wider self-blame research and "links, not proof". FC-011 appears only in `limitations` and is written as contested.
2. Claims match the ledger: PASS — 15 claims. All ids are green-lit, kind and status are copied exactly (FC-026 mechanism/theoretical, FC-027 limitation/supported, FC-021 limitation/supported). Statements say the same as the ledger and are no stronger. Each claim cites only sources the ledger lists for it, with at least one "supports". FC-026's excerpts ("reasons bring relief", Risse's "relieving the pain while poisoning the wound") are evidence fields, not text Zeph says, so they don't break the paraphrase-only rule.
3. Indicators: PASS — unchanged since the approved round. 6 indicators, everyday words, grounded in FC-001/FC-007/FC-008/FC-013. None names the item. Indicators 1–2 set it apart from mind-reading.
4. No diagnosis: PASS — "depression" only describes study samples. OCD is named only as the research field of a look-alike. A limitation tells Zeph not to read anything clinical into the person.
5. Plain English: PASS — no banned words. "Polemical" in the new limitation is explained by the words around it ("not from studies of people's lives"), so it's acceptable for Zeph.
6. Limitations: PASS — 10. Look-alikes named, both Myths (FC-014, FC-017) corrected, the contested point written as contested. The new FC-021 and FC-027 limitations are present.
7. Kindness: PASS — nothing blames the person, their parents or their faith.
8. Operational: PASS — says when to use it, what to explore and what not to assume. The new limitations tell Zeph plainly what not to do (no guessed origins; Nietzsche only as a philosopher's view). Narrower than the CBT framework.
9. Fit for Zeph (mechanism): PASS — Zeph could offer one gentle "maybe it's not all on you". The Nietzsche view adds a "maybe it gives the hurt a reason" angle, framed as a philosopher's idea.
10. Right type: PASS — a causal "why" (taking on blame that doesn't fit, kept going by what blame seems to give). `mechanism` is right.
11. origins: PASS — `origins: []` is correct. The fact-check cleared no route from either angle. Psychology: FC-019 and FC-020 are DO NOT USE, because the CPIC self-blame scale cannot pick out blame that doesn't fit the facts (FC-023), and FC-012 is not cleared for origins. Philosophy: Nietzsche FC-024 and FC-025 are DO NOT USE (a history of a culture, not of one life; about sin rather than everyday events). Every other philosophy lead was rejected with a reason. I checked the ledger and agree that nothing holds a route. A limitation opens with "Little is known about how this develops" and tells Zeph never to suggest or guess where the habit came from, naming parents' arguments and being blamed by a parent. It rests on FC-021, which is green-lit. The round 1 wording fault in this limitation is fixed (see line 1).
12. reflection_questions: n/a
13. misreadings: n/a
14. steps: n/a
15. dose: n/a
16. signs_its_working: n/a
17. obstacles: n/a
18. not_when: n/a
19. Links: PASS — a mechanism, so `"links": {}`, which is correct.
20. No field of another type: PASS — only `origins` is added. `content` is `{}`. Nothing is hidden in another field.

## Requested checks
- FC-026 stays within the ledger. It names no faith, church, priest or family in `mechanism`, the claim or Zeph-facing text. It doesn't quote Samuel's translation. It is worded as a philosopher's view, is used only in `mechanism` (never as an origin), and always comes with FC-027: both as a claim and as the limitation that comes right after it. It is not paired with Janoff-Bulman as support for "healthy" self-blame. The one mention of "religious guilt" is FC-027's own description of Nietzsche's account, and the same limitation forbids using it as where the person's self-blame came from.
- Seven new sources (grych-2003, shelton-2008, fosco-2010, fear-2009, nietzsche-genealogy-1913, sep-nietzsche, risse-2001). Each is cited by FC-021, FC-026 or FC-027 and listed in the ledger for that claim.

## Failures to fix
None. Lint PASS. The only change since round 1 is `version.limitations[0]`; every other field, claim and source is the same as in round 1 and still passes.
