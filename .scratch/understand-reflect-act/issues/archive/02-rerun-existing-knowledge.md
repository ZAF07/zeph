# 02 — Re-run existing knowledge with the new fields (release gate)

Status: completed
Track: owner (with a pipeline agent)
Blocked by: 01

## Parent

`../PRD.md`: "Knowledge pipeline", Further Notes; user stories 98–100. `../GRILL.md`: D5 (split rule), D15, D23, D28 (origins from any domain).

## Why

The release must ship with the new fields **filled** for the knowledge already in dev and production, not empty columns. Reflect and Act have nothing to read otherwise.

## What to do

Run in `knowledge_pipeline/` (a Claude Code session opened in that folder), after 01 is merged.

1. **Split review.** For each `concept` item, decide whether it holds a causal "why" to split out as a new `mechanism` item, or should be retyped. Starting list: `bad-faith` (retype), `second-arrow`, `kinds-of-desire`, `non-attachment`, `dichotomy-of-control` (seeded). The owner decides each; record it below. An item's type is on `knowledge_items`, so retyping is a data change the owner decides how to make.
2. **Links.** For every construct and mechanism, at least one linked concept (`pairs_with`) and one linked practice (`targets`). Where none exists, `find-items` proposes new items.
   - **Any domain, every item (D28).** Any field of any item may rest on philosophy or contemplative texts, not only psychology. Such a claim is worded as a proposal ("X proposed…; Y reads it as…"), never as proof. Add this rule, with a good/bad example, to item-craft (once, for all fields), and a matching line to item-critic's checklist.
   - **A finding that does two jobs is split (D5, D28).** For every item: a way of seeing found while researching a construct or mechanism becomes a concept item that `pairs_with` it; something to try becomes a practice item that `targets` it. `find-items` proposes them. (Example: `personalisation`'s Nietzsche origin also gives the lens "not every hurt is a verdict on you".)
3. **Re-run** every existing item through `build-item` so it gets a new version with its per-type fields; concepts and practices also get their links (constructs and mechanisms carry `"links": {}`; their links live on the concepts and practices that point to them). Owner reviews and approves each (`./kp approve`).
4. **Gate:** every published item has every field its type requires; every link resolves. `./kp lint` clean on all items.

## Acceptance criteria

- [x] Split decisions recorded for every concept item — evidence: Split decisions table covers all 18 concepts in the approved seed folder.
- [x] Every published item has a new version with its type's fields filled to the minimum depth (`./kp lint` output) — covers every item, old and new — evidence: 63 seed files all approved 2026-12-06; `./kp lint` on all 63: 63 PASS, exit 0 (10 Crossref WARN only).
- [x] Every construct and mechanism has at least one `pairs_with` concept and one `targets` practice — including items added during this issue (new mechanisms, gap items, spin-off concepts and practices) — evidence: checked over all 63 seed files: all 23 have a concept; 21 of 23 have a practice. **Owner-accepted exceptions:** `personalisation` and `intolerance-of-uncertainty` (no practice cleared); carried to issue 17.
- [x] Across all items, every claim from a philosophical or contemplative source says who proposed it and is worded as a proposal, not proof; every lens or practice found inside another item's research has its own linked item (item-critic checklist ticked) — evidence: (a) wording: item-craft "Views are worded as views, in every field" with item-critic checking it on every item (each critique.md). (b) **Owner decision (2026-12-06):** building the found lenses and practices is deferred to issue 17; they are collected in `knowledge_pipeline/batches/2026-12-06-spin-offs.md`. Lenses already built here: amour-propre, ideal-self, assent.
- [x] Approved knowledge loads into a fresh worktree database with no errors, and old versions are retired (Formulations keep their pinned version) — evidence: empty DB: 63 added, 0 errors, 77 links; on a copy of main's DB: all 50 old versions retired, 63 published; a test Formulation pinned to rumination v1 still pointed at v1 (now retired) after the load, with v2 published.

## Notes

- Releasing issues 07, 09 and 10 to production waits for this gate.
- Agents 07 and 09 can test against a few items approved early.

## Split decisions (owner, 2026-12-06)

| Concept | Decision | Why |
|---|---|---|
| `bad-faith` | Retype to `mechanism` | Only a why; nothing left for a concept. The loader takes the type from the approved file. |
| `dichotomy-of-control` (seeded) | Split: new mechanism `trying-to-control-the-uncontrollable`; concept stays | GRILL D5's own example. |
| `second-arrow` | Keep concept; pair with `experiential-avoidance` | Its why is already that mechanism, with better evidence. |
| `kinds-of-desire` | Keep concept | Its why rests on Epicurus alone, too thin to offer as a reason. |
| `non-attachment` | Keep concept | Its why is a religious teaching plus cross-sectional surveys; overlaps `experiential-avoidance` and `rumination`. |
| `amor-fati`, `beginners-mind`, `equanimity`, `eudaimonia`, `golden-mean`, `impermanence`, `the-absurd`, `three-kinds-of-friendship` | Keep concept | Lenses or values, no why to offer as a reason. |
| `assent`, `unconditional-self-acceptance`, `akrasia`, `i-thou`, `amour-propre`, `ideal-self` (new in this issue) | Built as concepts | Owner picked them as concepts (gap batch; lens picks under the lens rule), so there was no why to split out. |

## Plan (as it stands, 2026-12-06)

1. One link map (below), kept up to date; `find-items` proposes items only for gaps and spin-offs.
2. Constructs and mechanisms first (they link to nothing), then concepts and practices (they carry the links).
3. Existing pipeline items: light re-run (add the new fields' evidence on top of the existing ledger). Seeded items and new items: full build.
4. Origins: researched from both psychology and philosophy for every construct and mechanism (see "Current rules").
5. Each item goes researcher → fact-checker → writer → critic → lint, then to the owner, approved one by one as it is ready, and committed right after approval.

## Link map (current, 2026-12-06)

Links are written on the concept or practice. Writer and critic still drop any link the research doesn't support. New items: `unconditional-self-acceptance`, `akrasia`, `i-thou`, `behavioural-experiments` (gap batch); `amour-propre`, `ideal-self` (spin-off lenses).

| Construct / mechanism | Concept (`pairs_with`) | Practice (`targets`) |
|---|---|---|
| all-or-nothing-thinking | golden-mean | examining-impressions, cognitive-reappraisal |
| anxious-attachment | unconditional-self-acceptance, i-thou | self-compassion, loving-kindness |
| avoidant-attachment | i-thou | affect-labelling, self-compassion |
| bad-faith | the-absurd | values-clarification, evening-review |
| catastrophising | dichotomy-of-control | examining-impressions, cognitive-reappraisal, decentering, behavioural-experiments |
| emotional-reasoning | beginners-mind, equanimity | examining-impressions, affect-labelling, decentering |
| emotional-suppression | second-arrow | affect-labelling, cognitive-reappraisal |
| experiential-avoidance | second-arrow, non-attachment, equanimity | urge-surfing, body-scan, values-clarification, behavioural-activation |
| impostor-phenomenon | dichotomy-of-control, unconditional-self-acceptance, amour-propre, ideal-self | self-compassion |
| intolerance-of-uncertainty | impermanence, dichotomy-of-control, the-absurd | breathing-space, decentering |
| learned-helplessness | dichotomy-of-control | ~~behavioural-activation~~ (dropped at fact-check), behavioural-experiments (owner, 2026-12-06) |
| mind-reading | beginners-mind | examining-impressions, behavioural-experiments |
| people-pleasing | golden-mean, amour-propre | values-clarification, self-compassion |
| perfectionism | golden-mean, dichotomy-of-control, unconditional-self-acceptance, amour-propre, ideal-self | self-compassion |
| personalisation | dichotomy-of-control | examining-impressions, view-from-above |
| procrastination-as-mood-repair | akrasia | self-compassion, behavioural-activation, urge-surfing |
| rejection-sensitivity | unconditional-self-acceptance | loving-kindness, self-compassion |
| rumination | impermanence, non-attachment, second-arrow | decentering, breathing-space, behavioural-activation |
| safety-behaviours | dichotomy-of-control | behavioural-experiments, urge-surfing |
| shame-and-guilt | unconditional-self-acceptance | self-compassion, evening-review |
| should-statements | amor-fati, dichotomy-of-control, ideal-self | examining-impressions, self-compassion |
| social-comparison | kinds-of-desire, eudaimonia, amour-propre | gratitude-practice, view-from-above |
| trying-to-control-the-uncontrollable | dichotomy-of-control | negative-visualisation, view-from-above |

No links: `savouring`, `three-kinds-of-friendship` (no clear fit). No gaps left in the map.

## Current state (kept up to date; dated notes below are history)

### Current rules (owner decisions, 2026-12-06)

- **Origins, both angles:** every construct and mechanism has its origins researched from psychology (longitudinal, developmental, or adults recalling childhood, hedged) **and** philosophy or contemplative traditions (a primary text plus a scholarly reading that speaks to this pattern, or a peer-reviewed philosophy paper giving its own account). The researcher's own joins, neighbouring ideas and accounts of what everyone goes through do not count.
- **No cap:** every cleared route goes in; none is dropped to make room.
- **0 or 1 origins only when the evidence isn't there**, never padded, and then a limitation must begin "Little is known about how this develops" and tell Zeph never to guess. Lint enforces it. Reflect skips the origins step with 0 and offers only the listed route with 1 (recorded in issue 07).
- **Views worded as views, in every field:** anything resting on a philosopher's or theorist's account says whose view it is, never as fact.
- **Spin-offs:** in any item's research, a way of seeing becomes a concept candidate and something to try a practice candidate, flagged for the owner to pick; never put into the item it came from. Approved items need no new version (the link lives on the new item).
- **Acceptance criteria cover every item**, including ones added during this issue.
- Where written: `item-craft`, `researcher`, `fact-checker`, `item-critic`, `find-items`, `scripts/item_rules.py` (+ tests).

### Status

- **Approved and committed (23):** all-or-nothing-thinking, anxious-attachment, avoidant-attachment, bad-faith (retyped to mechanism), catastrophising, emotional-reasoning, emotional-suppression, experiential-avoidance, impostor-phenomenon (v3, 7 origins), intolerance-of-uncertainty, learned-helplessness, mind-reading, people-pleasing, perfectionism, personalisation, procrastination-as-mood-repair, rejection-sensitivity, rumination (5 origins), safety-behaviours, shame-and-guilt, should-statements, social-comparison, trying-to-control-the-uncontrollable (new). All constructs/mechanisms done.
- **Back-fill of philosophy origins: done.** impostor-phenomenon gained 4; the other six found none that cleared (records kept, items unchanged).
- **Concepts approved (18/18, all done):** golden-mean, amor-fati, equanimity, eudaimonia, beginners-mind, impermanence, kinds-of-desire, second-arrow, the-absurd, non-attachment, assent, three-kinds-of-friendship, i-thou, amour-propre, unconditional-self-acceptance (anxious-attachment link dropped), akrasia, dichotomy-of-control (7 links incl. learned-helplessness, safety-behaviours; catastrophising, impostor dropped)., ideal-self.
- **Practices in progress:** affect-labelling (fact-check done; dose = lab protocol only, hedged; targets emotional-reasoning only — emotional-suppression, avoidant-attachment dropped, both still have another practice planned), behavioural-activation, loving-kindness, self-compassion (research).
- **Owner decisions (2026-12-06):** (1) held-back extra links are NOT added in issue 02; noted for a later pass: non-attachment→trying-to-control-the-uncontrollable; unconditional-self-acceptance→people-pleasing, social-comparison; akrasia→should-statements, shame-and-guilt; ideal-self→shame-and-guilt, people-pleasing. (2) Spin-off ideas are not built in issue 02; collect them, de-duplicated, into `knowledge_pipeline/batches/2026-12-06-spin-offs.md` for the owner to pick later as a new issue.
- Owner (2026-12-06): non-attachment may also link `emotional-suppression` and `social-comparison` if the fact-check supports them.
- **Link map changes from fact-checks:** equanimity and beginners-mind both drop `emotional-reasoning` (no source support). That leaves emotional-reasoning with no paired concept → gap; owner chose to build `assent` (concept, stoicism; full build; brief written; pairs_with emotional-reasoning + catastrophising/mind-reading if supported). Concepts list is now 18.
- Scratchpad collision seen (two agents shared a temp file name); ledgers checked clean. Agents now told to use item-named scratch files.
- **Rule (mine, 2026-12-06):** genes/heritability is never an origin; it goes in limitations.
- **Still to do — concepts (17):** amor-fati, beginners-mind, equanimity, eudaimonia, golden-mean, impermanence, kinds-of-desire, non-attachment, second-arrow, the-absurd, three-kinds-of-friendship; dichotomy-of-control (seeded); unconditional-self-acceptance, akrasia, i-thou (gap batch); amour-propre, ideal-self (spin-offs; frameworks `rousseau` and `psychoanalytic-psychology` added).
- **Still to do — practices (17):** affect-labelling, behavioural-activation, body-scan, breathing-space, cognitive-reappraisal, evening-review, examining-impressions, gratitude-practice, loving-kindness, negative-visualisation, savouring, urge-surfing, view-from-above; self-compassion, values-clarification, decentering (seeded); behavioural-experiments (gap batch).
- **Then the gate:** `./kp lint` on every item, `./kp items --gaps` empty, a fresh worktree database loads approved knowledge with no errors and old versions retired.

## HANDOFF 2 — read this first (fresh session, written 2026-12-06 late)

You are the agent on this issue. Work only in the worktree `/Users/zaffere/projects/ai-chat-companion-ura-02` (branch `ura-02-rerun-knowledge`); run `kp` from `knowledge_pipeline/` with `unset VIRTUAL_ENV; ./kp ...`. Talk to the owner in short, plain English. The older HANDOFF below is superseded for status, but its **Per-item procedure** and **Rules learned** still apply (plus the extra rules here).

### Where things stand
- **Approved and committed (61 of 63):** all 23 constructs/mechanisms, all 18 concepts, 20 of 22 practices (latest commit `1e230854`). Practices: affect-labelling, loving-kindness, behavioural-activation, cognitive-reappraisal, body-scan, self-compassion, breathing-space, evening-review, behavioural-experiments (new), examining-impressions, negative-visualisation, gratitude-practice, closeness-conversation ("Opening up a little at a time", new), savouring, urge-surfing, view-from-above, mastery-experiences ("Small wins", new), values-clarification, shades-of-grey ("Seeing the shades of grey", new), musts-to-preferences ("Wanting without demanding", new).
- **Two practices left, both written and lint PASS, both critic round 1 = REVISE (small fixes, listed below):**
  - `decentering` (seeded, full build). Targets rumination ("may help step back from"), catastrophising and emotional-reasoning (both "by the idea only"). Fact-check gates passed (I ran them).
    - **Critic round 1 done: REVISE, 6 small text fixes** (all in `items/decentering/critique.md`): limitations[7] "Not shown to be the reason…" + "decentering and similar processes"; definition "the matching skill"; delete indicators[6] (uncleared CFQ wording, FC-052); FC-039 add Lacaille 2014 (doi 10.1016/j.appet.2014.01.072, details in items/urge-surfing/research.md S13) as `supports` or reword to one study; limitations[4],[6] "It can sound like…"; plain words for "non-clinical adults". → send to an item-writer (or do yourself), lint, then critic round 2.
  - `tuning-your-feed` ("Tuning your feed", new, fills social-comparison). Target social-comparison, hedged (one trial, social media only, self-ratings unchanged, offline untested). Fact-check gates passed (I ran them).
    - **Critic round 1 done: REVISE, 3 small fixes** (all in `items/tuning-your-feed/critique.md`): FC-041 "raised symptoms" → "raised low-mood, worry or attention scores" (drop the "What is known and not known:" lead-in to stay under 300 chars); sign no. 4 (less app time) add a hedge like sign 5 ("small, and did not hold up"); obstacle "I need it for work": mark the work-account idea "a suggestion, not tested" or drop it. → do yourself (small python edit) or send to a writer, lint, then critic round 2.
  - **Next step for each:** open `items/<slug>/critique.md`. If it has a dated "round 1 (2026-12-06)" verdict, act on it (REVISE → send fixes to a writer; tiny fixes do yourself with a small python edit, then lint). If there is no round-1 section, launch a new item-critic. Then lint → show the owner a short summary → on "approve": `./kp approve <slug>` → commit `knowledge_pipeline/items/<slug>` + `src/companion/seed/approved_knowledge/items/<slug>.json` + `tiers.yaml` + this file.
- **Uncommitted right now:** this file's latest notes; `items/decentering/` and `items/tuning-your-feed/` (whole folders); `items/personalisation/practice-gap-search.md`; `items/social-comparison/practice-gap-search.md`. Commit them with the approvals.

### Gaps (every construct/mechanism needs ≥1 practice)
- Filled by new practices: avoidant-attachment (closeness-conversation), learned-helplessness (mastery-experiences), all-or-nothing-thinking (shades-of-grey), should-statements (musts-to-preferences), social-comparison (tuning-your-feed, once approved), people-pleasing and bad-faith (values-clarification, hedged).
- **Accepted gap (owner, 2026-12-06): `personalisation`** — known exception; keeps the dichotomy-of-control concept. The final `./kp items --gaps` check will list it; record it as the one allowed exception (don't add a weak link, don't change the tool unless the owner asks).

### Owner decisions this session (also in Comments below)
- Gap practices are built with two conditions (those items only): be clear what we know and don't (tag study / indirect / view / inference; a "known / not known" section), and go wider than one protocol (smaller studies, mindfulness, philosophy).
- Every research brief from now on asks for psychology, philosophy AND mindfulness.
- Deferred to issue 16 (`16-practice-cross-domain-pass.md`, needs-triage): a philosophy/mindfulness pass on behavioural-activation, cognitive-reappraisal, self-compassion, affect-labelling, gratitude-practice.
- Issue numbers: main already has 11–15; the next free number after 16 is 17.
- Napier & Mangat 2026 (values-clarification): abstract only is fine; the publisher blocks scripted downloads — never work around a bot check.

### Extra rules learned this session
- Tell every agent: scratch files ONLY in the session scratchpad (`/private/tmp/claude-501/s/<session>/scratchpad/` — use the new session's own scratchpad path), never in `knowledge_pipeline/`.
- Run the DOI gate with a retry loop on Crossref 429 (`for i in 1 2 3; do ./kp tier --dois <slug> > file 2>&1; grep -q 429 file || break; sleep 40; done`), and don't pipe it into `tail` when you need the exit code.
- `./kp approve` once printed all checks then hung on exit; if it does, confirm "added … (published)" and the seed file exist, then stop the process.
- macOS has no `timeout` command.
- Don't add a DOI prefix to `tiers.yaml` if a ledger already writes that source at a different tier (the audit then fails; happened with 10.5664).
- No clinical words like "symptoms" in fields Zeph reads; explain jargon (MBCT, ACT, REBT, CBT, DBT) at first use in each field.

### After the last two approvals (closing steps)
1. Add decentering's and tuning-your-feed's "## Spin-off candidates" to `knowledge_pipeline/batches/2026-12-06-spin-offs.md` (replace the two "to be added" placeholders).
2. Gate: `./kp lint` on every item; `./kp items --gaps` shows only `personalisation` (accepted); a fresh worktree database loads approved knowledge with no errors and old versions retired.
3. `/post-implement` (acceptance criteria with evidence), then `git fetch origin && git rebase origin/main` (main has archived several issue files and added 11–15 — keep both sides), full test suite, push, `gh pr create --fill`. Mention shared files in the PR: issue 07, `tiers.yaml`, `frameworks.json`, `scripts/item_rules.py` + tests, and the new issue 16.
4. Tear down: `make worktree-teardown`; after merge remove the worktree folder and the local + remote branch.

## HANDOFF — SUPERSEDED by HANDOFF 2 above (fresh session, 2026-12-06)

You are the agent working on this issue. You keep this file accurate yourself; the owner reviews and approves items. Work only in the worktree `/Users/zaffere/projects/ai-chat-companion-ura-02` (branch `ura-02-rerun-knowledge`), running `kp` from `knowledge_pipeline/` with `unset VIRTUAL_ENV; ./kp ...`. Talk to the owner in short, plain English.

### Where things stand
- **Done and committed:** all 23 constructs/mechanisms, all 18 concepts (latest commit `4053d77b`). `./kp items --gaps` now shows only "no practice" gaps (expected until practices are approved).
- **Practices (17) — none approved yet:**
  - `affect-labelling`: critic **PASS (round 3)**, lint PASS → **show the owner and ask approval**. Targets `emotional-reasoning` only (emotional-suppression and avoidant-attachment dropped by fact-check). Dose = the lab protocol (about 15 min, two days in a row, ~10 goes, checked a week later) plus "no daily-life dose has been tested". Its files are uncommitted until approved.
  - `behavioural-activation`, `loving-kindness`, `cognitive-reappraisal` (light re-runs) and `self-compassion` (seeded, full build): **research is complete for all four** (notes below). Next step for each: fact-check.
  - `loving-kindness`: **research DONE** (Re-run section R-15 to R-32; file not yet committed). Next: fact-check. Doubts for the fact-checker: researcher recommends DROPPING both targets (rejection-sensitivity: Keng & Tan 2018 found no help after a staged rejection; anxious-attachment: only weak, indirect support, R-23 cuts both ways, keep only if R-23/R-26 clear as Thin). If both drop, `rejection-sensitivity` and `anxious-attachment` rely on `self-compassion` for a practice, so check it covers them. Dose candidate R-15 (Fredrickson 2008: 15–20 min, at least 5 days a week, about 7 weeks). Step timings are the researcher's estimate; "never someone hurting you now" has no direct source; R-15/R-20/R-22/R-23 are the same lab; don't give the Schlosser 25.6% figure (FC-020) as a rate.
  - `behavioural-activation`: **research DONE** (Re-run section R-15 to R-33; not committed). Next: fact-check. Researcher's view on targets: keep rumination; keep experiential-avoidance and procrastination-as-mood-repair, both hedged (EA link weak: R-25 measured avoidant behaviour, R-26 found no change); **drop learned-helplessness**, since no study ties BA to it. ⚠️ In the link map, BA is the ONLY practice planned for `learned-helplessness`: if the fact-check confirms the drop, tell the owner about the gap (options: another practice from the list, or a new one). Self-help dose rests on one small app pilot (R-20) and a meta-analysis of mostly guided programs (R-21); therapist versions R-17/R-18. Steps are second-hand (the Brief BA manual wasn't opened). The severe-low-mood not_when is the researcher's own inference. S38 (an Iranian trial on suicidal thinking) must never be used to offer BA to someone with suicidal thoughts.
  - `self-compassion`: **research DONE** (full research.md, R-01 to R-29; not committed). Next: fact-check. Researcher's view on targets: keep perfectionism and shame-and-guilt (trial evidence); keep procrastination-as-mood-repair, anxious-attachment and rejection-sensitivity hedged (Thin); **drop avoidant-attachment, impostor-phenomenon, people-pleasing and should-statements** (no or only correlational evidence). Dose candidate: 20 min a day for 3 weeks (Albertson 2015: one waitlist trial, high dropout, mostly white women, Neff co-author). The edge over active controls may vanish (Wilson 2019, Borgdorf 2025). Backdraft is the MSC founders' clinical account and has never been measured; the crisis not_when rests on "MSC is not therapy" plus meditation-harm data. Wohl 2010 and Sakız 2015 are weak.
  - `cognitive-reappraisal`: **research DONE** (Re-run section R-15 to R-36; not committed). Next: fact-check. Researcher's view on targets: keep emotional-suppression (Gross 1998, Butler 2003, Webb meta-analysis; whether practice breaks the suppression habit is mixed: Goldin 2014 found no change, Kivity 2021 had no control); keep catastrophising hedged (threat-reappraisal studies don't measure catastrophising by name); drop all-or-nothing-thinking, which still has examining-impressions. Dose candidate: the ReApp app (a few minutes, about 3 times a day, 3 weeks), from one Zürich lab with mostly female students; the no-app comparison is only in a preprint (T6), and "a few minutes" is the researcher's estimate. The controllability failed replication was of Haines 2016, not Troy 2013 (this item's own FC-011 rules it Contested and usable with a hedge). The real-harm not_when leans on Ford 2019 and Perez & Soto 2011. There is no source for "wants to be heard, not reframed" or for crisis: reuse a cleared crisis limitation. Step 8, two obstacles and all the signs are the researcher's own synthesis.
  - **All four research agents finished before the handoff.** Every practice research file above is complete.
  - ⚠️ **Practice gaps if the fact-checks confirm the researchers' drops:** `avoidant-attachment` (affect-labelling already dropped it; self-compassion would too), `impostor-phenomenon` (self-compassion was its only planned practice), `learned-helplessness` (behavioural-activation was its only one). Also check `rejection-sensitivity` and `anxious-attachment` if loving-kindness drops them (self-compassion keeps them, hedged). `people-pleasing` keeps values-clarification and `should-statements` keeps examining-impressions. Raise any real gap with the owner once the fact-checks settle it; never keep a weak link to fill a gap.
  - **Uncommitted at handoff** (commit only with the owner's OK or with an approval): this issue file's latest edits, `items/loving-kindness/research.md`, the `affect-labelling` files, `tiers.yaml`, and any research the other three agents finished.
  - Not started: `body-scan`, `breathing-space`, `evening-review`, `examining-impressions`, `gratitude-practice`, `negative-visualisation`, `savouring`, `urge-surfing`, `view-from-above` (light re-runs); `values-clarification`, `decentering` (seeded, full builds); `behavioural-experiments` (new, full build).
  - Link candidates (`targets`) for each practice are in the **Link map** table above (right-hand column) and in each brief's Re-run section. Every construct/mechanism must end with ≥1 practice that targets it. Already known: `emotional-suppression` now relies on `cognitive-reappraisal`; `avoidant-attachment` on `self-compassion`. If a fact-check drops the only practice for an item, tell the owner (never keep a weak link to fill a gap).

### Per-item procedure (don't skip steps)
1. **Research** (researcher agent): light re-run = append a dated Re-run section, never renumber; full build = new research.md. Ask for steps, dose (T1 source), signs_its_working, obstacles, not_when (each with a source), link support per target, spin-off candidates.
2. **Fact-check** (fact-checker agent): append claims, amend the single Green-Light. Then **run the gates yourself**: `./kp tier --audit <slug>` and `./kp tier --dois <slug>` must both exit 0 (retry on Crossref 429/network error after ~40 s).
3. **Write** (item-writer agent), then **critique** (item-critic agent, ≤3 rounds; send fixes back to the same writer with SendMessage, then the same critic for the next round). Tiny fixes (one phrase) you may make yourself with a small python edit, then lint.
4. `./kp lint <slug>` passes → show the owner a short summary (links, steps/dose, signs, not_when) and ask approval.
5. On "approve": `./kp approve <slug>`, then commit `knowledge_pipeline/items/<slug>` + `src/companion/seed/approved_knowledge/items/<slug>.json` + `knowledge_pipeline/.claude/skills/source-tiering/tiers.yaml` + this issue file. (Commit after approvals is allowed by knowledge_pipeline/CLAUDE.md; other commits: ask.)

### Rules learned (put the relevant ones in every agent prompt)
- Up to **6 agents at once** (owner OK). Tell every agent to use **scratch files named after its item** (two agents once overwrote each other's temp file).
- A fact-check note inside Green-Light that names a DO NOT USE id breaks the audit.
- **Practice dose:** must be a green-lit `finding`. If only a lab protocol exists, word it as "the protocol/trial used…" and say no daily-life dose has been tested; if nothing can back a dose, stop and ask the owner.
- **not_when:** word harms from neighbouring research as "may not suit" / "could add blame", never "proven to harm"; crisis entries point to Zeph's safety path (second-arrow FC-037 / Ribeiro 2018 pattern). Never quote Lindahl 2017 figures as rates. "Spiritual bypass" is unsupported (Cashwell never measured it) — keep the caution, drop the label.
- **Views worded as views** in every field (claims, components, question `about`s, corrections). Psychology parallels are labelled "parallel only".
- **Spin-offs never go into an item** (critics catch them in questions, applicability and steps).
- No diagnoses about the person; no wording that blames a parent; no abuse suggestions; genes/heritability is never an origin.
- `version.content` stays `{}`. Old `approval` blocks are fine; `./kp approve` rewrites them.
- Misreadings must be readings people really hold; otherwise word them "It can sound like…".

### Owner decisions this session (also in Current state)
- Held-back extra links are **not** added in issue 02 (list in Current state).
- Spin-offs are **not** built in issue 02. Before closing, gather every fact-check's "## Spin-off candidates" into `knowledge_pipeline/batches/2026-12-06-spin-offs.md` (grouped, de-duplicated, overlaps with existing items marked) for the owner to pick later as a new issue.

### After all 17 practices are approved
1. Write the spin-offs batch file (above).
2. Gate: `./kp lint` on every item; `./kp items --gaps` empty; a fresh worktree database loads approved knowledge with no errors and old versions retired.
3. `/post-implement` (acceptance criteria with evidence), then rebase onto origin/main, full test suite, push, `gh pr create --fill`. Mention shared files in the PR: issue 07 (`.scratch/understand-reflect-act/issues/07-reflect.md`), `tiers.yaml`, `frameworks.json`, `scripts/item_rules.py` + tests.
4. Tear down everything: `make worktree-teardown`, then (after merge) remove the worktree folder and the local + remote branch.

## Comments

### Prompts: build on prod's text (owner, 6 Dec 2026)

Before changing any prompt, start from the prompt as it is on prod, plus the changes of the migrations prod hasn't run yet. Prod is at migration 0137 (checked 6 Dec 2026, read-only), so 0138 to 0145 (and anything merged after) haven't run there.

- **Prompts an Admin edited on prod:** `persona`, `persona_outlook`, `response_prompt`, `understanding_prompt`. Copies (read-only, 6 Dec 2026) are in `../prod-prompt-copies/`. The seed differs from them, so change prod's text, not the seed's. A reload migration (`reload_prompt_unless_edited`) keeps prod's edit, so also write hand-merge steps in `docs/PROMPT_EDITS_AND_DEPLOYS_GUIDE.md`, with paste spots that exist in prod's text, or bring the seed in line with prod's text first.
- **Prompts on prod still at an old seed:** `reply_plan_prompt` (0139 reloads it), `memory_processing_prompt` and `life_thread_keeping_prompt` (0139), `curiosity_keeping_prompt` (0141). On deploy the unrun migrations reload them, so the current seed (which already has those migrations' changes: Life Map, purpose, Journeys, Follow-ups) is what prod will have. Build on the current seed, and use its hash as the previous seed hash in your migration.
- **Prompts on prod that equal the seed:** all the others. Build on the seed.
- Re-check on the day: `ssh zeph-deploy` read-only, `alembic_version` and each prompt's hash (see the guide, "Before a deploy"). Copy a prompt again if it was edited since.

### 2026-12-06 — progress

- Gap batch `knowledge_pipeline/batches/2026-12-06-link-gaps.md`: owner kept all 5 (trying-to-control-the-uncontrollable, unconditional-self-acceptance, akrasia, i-thou, behavioural-experiments).
- Briefs: every existing item's `brief.md` has a "Re-run (2026-12-06, issue 02)" section with its new fields and link candidates; the 10 seeded and 5 new items have fresh briefs (full builds).
- Order: constructs/mechanisms first (no links), then concepts and practices.
- Group 1 (in progress): all-or-nothing-thinking, anxious-attachment, avoidant-attachment, bad-faith, emotional-reasoning, emotional-suppression, impostor-phenomenon, intolerance-of-uncertainty, learned-helplessness, mind-reading.
- all-or-nothing-thinking: critic BLOCKED (only 1 honest origin, FC-016). Owner chose one more targeted origin search (2026-12-06). If none found: fall back to accepting FC-019 as a weak origin, or allowing 1 origin.
- bad-faith: fact-check cleared exactly 2 origins, both philosophers' accounts (Thin/theoretical); flag at owner review.
- **Origins rule (owner decision, 2026-12-06):** 0 or 1 origins allowed ONLY when the evidence isn't there; never pad. Such an item must have a limitation saying "Little is known about how this develops" so Zeph never invents an origin. Lint enforces it (`knowledge_pipeline/scripts/item_rules.py`, `few_origins_problems`; tests in `tests/knowledge_pipeline/test_typed_item_lint.py`); `item-craft`, `fact-checker` and `item-critic` updated. Reflect skips the origins step with 0 and offers only the listed one with 1: recorded in issue 07 (shared file edited for this).
- Philosophy/mindfulness origin searches (owner's idea): all-or-nothing-thinking found nothing usable (stays at 1, FC-016); emotional-reasoning Stoic routes at fact-check; mind-reading 0 so far, Fuchs (Sartre's look) at research.
- **Approved so far (11, committed):** group 1 complete — all-or-nothing-thinking (1 origin + little-is-known), anxious-attachment, avoidant-attachment, bad-faith (retyped to mechanism), emotional-reasoning (1 study + 2 Stoic origins), emotional-suppression, impostor-phenomenon, intolerance-of-uncertainty, learned-helplessness, mind-reading (0 origins + little-is-known); plus rejection-sensitivity.
- In progress (group 2): shame-and-guilt (fact-check), safety-behaviours, personalisation, trying-to-control-the-uncontrollable (research). Still to start: should-statements, social-comparison, the 6 seeded constructs/mechanisms, then all concepts (with links) and practices (with links), and the 4 new concepts/practice.
- **Origins from both angles (owner decision, 2026-12-06):** origin research always covers psychology AND philosophy/contemplative traditions, not philosophy only as a fallback; include a cleared route from each where one exists (max 4). `item-craft` and `researcher` updated. Open question to owner: back-fill philosophy origins on the 7 approved items whose origins are psychology-only.
- safety-behaviours: fact-check cleared 0 origins (FC-022 little-is-known); dedicated philosophy search running.
- **Back-fill (owner, 2026-12-06):** add philosophy/contemplative origins to the 7 approved items with psychology-only origins: anxious-attachment, avoidant-attachment, emotional-suppression, impostor-phenomenon, intolerance-of-uncertainty, learned-helplessness, rejection-sensitivity. Each: philosophy search → fact-check → writer (keep ≤4 origins, at least one per angle where cleared) → critic → owner approves a new version. Queued behind the 6 running items. (all-or-nothing, mind-reading, emotional-reasoning, bad-faith already covered both angles.)
- **No cap on origins (owner decision, 2026-12-06):** every cleared route from either angle goes in; never drop one to make room. Lint's max of 4 removed (`item_rules.py`), test now checks 6 origins pass; `item-craft` and `fact-checker` updated. During back-fill, also add any cleared route an earlier writer left out (e.g. impostor-phenomenon FC-025).
- **Approved (17, committed) as of now:** group 1 (10) + rejection-sensitivity, safety-behaviours (0 origins), shame-and-guilt, personalisation (0 origins), social-comparison (1 psych + 1 Rousseau), trying-to-control-the-uncontrollable (new; 1 Stoic), should-statements (1 Horney).
- Back-fill status: anxious-attachment, avoidant-attachment, emotional-suppression — no philosophy origin cleared (records committed, items unchanged). impostor-phenomenon — 4 philosophy + FC-025 added (critique). intolerance-of-uncertainty, learned-helplessness — fact-check. rejection-sensitivity — philosophy search.
- Seeded (full builds): catastrophising, experiential-avoidance, people-pleasing in research; perfectionism, procrastination-as-mood-repair, rumination queued. Then concepts (incl. dichotomy-of-control and 3 new) and practices (incl. behavioural-experiments) with links.
- **Lens rule (owner decision, 2026-12-06):** a philosophy origin that also gives a way of seeing becomes a separate `concept` item that `pairs_with` its source item (never put the lens in the construct/mechanism). Approved items need no new version — the link lives on the concept. Written into `item-craft`, `find-items` and `fact-checker` ("Lens candidates" note). Candidates in `knowledge_pipeline/batches/2026-12-06-lens-candidates.md` for the owner to pick: amour-propre, ideal-self, assent (likely overlaps examining-impressions).
- Back-fill done: impostor-phenomenon gained 4 philosophy origins + FC-025 (ready to approve); no philosophy origin cleared for anxious-attachment, avoidant-attachment, emotional-suppression, intolerance-of-uncertainty, learned-helplessness, rejection-sensitivity (records only; items unchanged).
- **General rules (owner decisions, 2026-12-06):** (1) views are worded as views in every field, not only origins (`item-craft`, new section); (2) spin-offs: in every item's research, a lens becomes a concept candidate and something to try a practice candidate, flagged as "Spin-off candidates" for the owner to pick (`item-craft`, `researcher`, `fact-checker`, `find-items`); (3) acceptance criteria cover all items, including ones added during this issue.
- New frameworks approved and added to `frameworks.json` (synced locally): `rousseau`, `psychoanalytic-psychology`. Lens picks (owner default): build `amour-propre` (rousseau) and `ideal-self` (psychoanalytic-psychology); skip `assent` (overlaps examining-impressions).

### 2026-12-06 — resume point (before context compact) — SUPERSEDED by HANDOFF above

- In flight when compacted (background agents; their results land in the item folders): fact-check `experiential-avoidance`, fact-check `catastrophising`, research `rumination`.
- `procrastination-as-mood-repair` research done → needs fact-check (doubts: Tice 2001 mood-repair experiment unreplicated — hedge, word as task-tied feelings; twin overlap with impulsivity disputed (Gustavson vs Loehlin & Martin); over-protection study single pandemic teen sample with unresolved sample size; parenting/neglect routes cross-sectional; Aristotle akrasia route needs procrastination = akrasia, which Stroud 2010 disputes, and overlaps the `akrasia` concept).
- `perfectionism` research done → needs fact-check (doubts: Frost scale's parental-expectations/criticism subscales may overlap the parent measures in Curran & Hill 2022 / Damian 2013 — check methods; origins explain concerns, not strivings; genes and generational-rise routes borderline; Horney 1939 ch. XIII + Paris 1997 as the philosophy route; depression link and "healthy strivings" contested).
- `people-pleasing` research done → needs fact-check (doubts: two Thin recalled-childhood psychology routes, one Rousseau/Wollstonecraft route with only general SEP readings; codependency claim lacks a T1/T2 source; fawning is "little tested", not "false").
- Resumed after compact (2026-12-06): fact-checks started for `people-pleasing`, `perfectionism`, `procrastination-as-mood-repair` (6 agents running).
- Fact-checks done, gates pass (I ran both): `experiential-avoidance` (2 psychology origins, FC-013/FC-016; no philosophy) → writer; `catastrophising` (1 origin FC-018 + little-is-known FC-023; Seneca only in mechanism) → writer. `rumination` research done → fact-check running. `procrastination-as-mood-repair` (2 psychology origins FC-014/FC-015; Aristotle DO NOT USE) and `people-pleasing` (FC-024 psychology + FC-028 Wollstonecraft, + little-is-known FC-030) fact-checks pass gates → writer. `perfectionism` (3 origins: FC-017, FC-018, Horney FC-020; concerns side only) passes gates → writer.
- Ruling (2026-12-06, mine): a genes/heritability claim is never an origin (no scene a person can recognise); it goes in limitations. Applied to perfectionism (fact-checker), procrastination-as-mood-repair and rumination (ledgers annotated).
- Owner approved and `./kp approve`d (2026-12-06): `experiential-avoidance` (2 origins), `perfectionism` (3), `catastrophising` (1 + little-is-known), `people-pleasing` (2 + little-is-known).
- Owner approved and `./kp approve`d: `procrastination-as-mood-repair` (1 origin + little-is-known). `catastrophising` origin route renamed to "Recalled hard times in childhood" (owner) and re-approved. `rumination` fact-check passes gates (5 psychology origins; no philosophy) → writer. Spin-off candidates from these fact-checks are listed in their fact-check.md files; to gather for owner later.
- For every seeded item: after research → fact-check (check gates myself: `./kp tier --audit` and `--dois`) → writer → critic (≤3 rounds) → `./kp lint` → owner approves → `./kp approve` → commit item folder + seed file (+ tiers.yaml).
- Then concepts and practices per "Current state" and the link map; build `amour-propre` and `ideal-self` with the new frameworks.

### 2026-12-06 — resumed from HANDOFF
- Checked: git status matches the handoff; all four practice research files are complete; `affect-labelling` lint PASS, waiting for owner approval.
- Running: fact-checks for `behavioural-activation`, `loving-kindness`, `self-compassion`, `cognitive-reappraisal`; research re-runs for `body-scan`, `breathing-space`.
- Owner approved and `./kp approve`d `affect-labelling` (v2, targets emotional-reasoning). First practice done (1/17).
- `loving-kindness` fact-check done, both gates pass (I ran them). Both targets dropped (rejection-sensitivity: Keng & Tan 2018 no effect; anxious-attachment: West 2022 argues against). targets = []. Dose FC-028 (one 2008 trial protocol) + FC-049. "Someone hurting you now" kept as hedged Thin advice (FC-034). → writer. rejection-sensitivity and anxious-attachment now depend on self-compassion for a practice.
- `behavioural-activation` fact-check done, gates pass (I ran them; DOI check retried after Crossref 429). Targets: rumination keep; experiential-avoidance and procrastination keep hedged; learned-helplessness DROPPED (FC-041 DO NOT USE). Dose FC-033 Thin (one 52-person app pilot + digital BA meta-analysis). → writer. ⚠️ Gap confirmed: learned-helplessness has no practice now — raised with owner.
- `cognitive-reappraisal` fact-check done, gates pass. Targets: emotional-suppression keep hedged ("tested alternative in the moment" only), catastrophising keep hedged, all-or-nothing-thinking dropped. Dose FC-024 (ReApp trial) + FC-025, no minutes (FC-042 DO NOT USE). → writer.
- `body-scan` research done (R-15 to R-26) → fact-check. `tiers.yaml`: added T1 prefixes 10.2196 (JMIR) and 10.21500.
- **Owner decision (2026-12-06):** learned-helplessness gap → added as a link candidate for `behavioural-experiments` (brief and link map updated). If its research can't support it, raise the gap again.
- `breathing-space` research done (R-15 to R-34): rumination keep hedged, intolerance-of-uncertainty drop; dose only an MBCT protocol (Crane 2014) → fact-check. Extra experiential-avoidance link not considered (owner: no extra links in issue 02).
- `self-compassion` fact-check done (41 claims), audit passes; DOI gate retrying after Crossref 429. Targets: perfectionism keep hedged, shame-and-guilt keep, impostor-phenomenon KEEP hedged (Liu, Wei & Russell 2023 RCT, missed by research — so no impostor gap), procrastination, anxious-attachment (correlational only), rejection-sensitivity (one experiment) keep hedged; avoidant-attachment, people-pleasing, should-statements drop. Dose FC-013 (Albertson trial, Thin). Asked owner about anxious-attachment (correlation only; would be its only practice).
- `loving-kindness` critic round 1: REVISE (4 wording fixes) → back to writer. `behavioural-activation` written, lint PASS → critic round 1.
- **Owner decisions (2026-12-06):** anxious-attachment keeps its hedged self-compassion link; avoidant-attachment gap → one targeted practice search (running, writes `items/avoidant-attachment/practice-gap-search.md`).
- `cognitive-reappraisal` written, lint PASS → critic round 1. `loving-kindness` round-1 fixes done → critic round 2.
- `self-compassion` DOI gate PASS on retry (36 DOIs) → writer when a slot frees. `behavioural-activation` critic round 1: REVISE (2 missing sources, FC-040/FC-047) → back to writer.
- Owner approved and `./kp approve`d `loving-kindness` (v2, no targets). Practices done: 2/17.
- `behavioural-activation` critic round 2 PASS, lint PASS → owner review. `cognitive-reappraisal` critic round 1 REVISE (foroughi-2021 DOI only in metadata); I fixed it (top-level doi + ledger line cites the DOI), audit and lint PASS → owner review.
- `body-scan` fact-check done (FC-024 to FC-038), both gates pass (I ran them). Target experiential-avoidance keep hedged (design only, FC-034/035). Dose FC-025 (trial protocols). My defaults on fact-checker's questions: no unsourced "see a doctor for worrying symptoms", no "practise at a more awake time". → writer. (Tried adding prefix 10.5664 to tiers.yaml; it clashed with the T2 guideline rating, so removed.)
- Started: `behavioural-experiments` research (full build, incl. learned-helplessness candidate), `evening-review` research.
- Avoidant-attachment practice search done (`items/avoidant-attachment/practice-gap-search.md`): no self-help practice with real evidence; mindfulness/LKM/security priming show no drop in avoidance. Near-miss: structured closeness conversation with a partner (Stanton, Campbell & Pink 2017 Study 3, one unreplicated couples experiment, Thin). Researcher recommends accepting the gap. Asked owner.
- Owner approved and `./kp approve`d `behavioural-activation` (v2) and `cognitive-reappraisal` (v2). Practices done: 4/17.
- `breathing-space` fact-check done (FC-022 to FC-044), both gates pass (I ran them). rumination keep hedged; intolerance-of-uncertainty dropped (FC-034 DO NOT USE). Dose FC-025 ("what the MBCT course asked") + FC-026. tiers.yaml: added 10.4306 (Psychiatry Investigation) T1; all practice audits still pass. → writer.
- `self-compassion` written, lint PASS → critic round 1.
- `body-scan` written, lint PASS → critic round 1. Started `gratitude-practice` research.
- **Owner decision (2026-12-06):** build a NEW practice `closeness-conversation` (framework attachment-theory) to fill the avoidant-attachment gap; be clear what we know and don't. Then (owner, for this avoidant case ONLY, not a general rule): don't copy the Stanton/Aron protocol word for word — go wider with lesser-known research, mindfulness and philosophy, each step sourced or marked as inference/view. Brief written; research running. Name may change.
- `body-scan` critic round 1 REVISE (2 wording fixes: "symptoms", explain MBCT/MBSR); I fixed both, lint PASS → owner review. `self-compassion` critic round 1 REVISE (4 fixes) → back to writer.
- Owner approved and `./kp approve`d `body-scan` (v2, targets experiential-avoidance hedged). Practices done: 5/17. `evening-review` research done (shame-and-guilt keep hedged, bad-faith drop; no T1 dose for the review alone) → fact-check. Extra rumination link not considered (owner rule).
- `self-compassion` critic round 2 PASS, lint PASS → owner review. `breathing-space` written, lint PASS → critic round 1. Started `examining-impressions` research.
- Owner approved and `./kp approve`d `self-compassion` (v2 over the seed, 6 targets). Practices done: 6/17.
- `breathing-space` critic round 2 PASS; I fixed two grammar slips (FC-029, FC-018), lint PASS → owner review. Started `negative-visualisation` research.
- Owner approved and `./kp approve`d `breathing-space` (v2, targets rumination hedged). Practices done: 7/17.
- `behavioural-experiments` research done (R-01 to R-28): safety-behaviours keep, catastrophising keep, mind-reading keep hedged, learned-helplessness DROP (no study; Furukawa 2018 cuts against). Spin-off 'mastery experiences' could serve learned-helplessness. → fact-check. Researcher added prefix 10.32872 to tiers.yaml.
- `examining-impressions` research done (R-15 to R-32): keep hedged catastrophising, mind-reading, emotional-reasoning, should-statements; drop personalisation and all-or-nothing-thinking (⚠️ AoN would then have no practice — cognitive-reappraisal also dropped it). No tested dose. → fact-check.
- `gratitude-practice` research done (R-15 to R-33): social-comparison link weak (keep hedged at most). Dose only trial protocols. Researcher added container domain psykologtidsskriftet.no to tiers.yaml. → fact-check.
- `evening-review` fact-check done (FC-026 to FC-049), both gates pass (I ran them). shame-and-guilt keep hedged; bad-faith dropped (still has values-clarification as candidate). Dose FC-029 (package trial) + FC-030, fields attributed (handbook / Seneca / trial). → writer.
- `closeness-conversation` research done: all claims tagged study/indirect/view/inference + known/not-known section. avoidant-attachment keep hedged (one unreplicated study; same lab's earlier avoidance finding failed replication). Researcher suggests the name "Opening up a little at a time" (slug unchanged) — ask owner. → fact-check.
- `negative-visualisation` research done (R-15 to R-28): trying-to-control-the-uncontrollable keep hedged (Stoic view only). No tested dose (only a bundled package trial). Brief vs long-dwelling versions clash; steps use the brief version. → fact-check.
- **Owner decision (2026-12-06):** `closeness-conversation` is named "Opening up a little at a time" (aliases closeness conversation, 36 questions, Fast Friends; slug unchanged).
- `evening-review` written, lint PASS → critic round 1.
- `behavioural-experiments` fact-check done (54 claims), both gates pass (I ran them). safety-behaviours, catastrophising, mind-reading keep hedged; learned-helplessness DROPPED (FC-048 DO NOT USE). Dose FC-022 + FC-023. → writer. ⚠️ learned-helplessness gap confirmed again — asked owner (mastery-experiences practice vs accept gap).
- **Owner decision (2026-12-06):** learned-helplessness gap → build a NEW practice `mastery-experiences` (working name "Small wins"), same approach as the avoidant one (wider search, study/view/inference tags, known/not-known). Brief written; research starts when a slot frees.
- `examining-impressions` fact-check done, gates pass (I ran them): catastrophising, mind-reading, emotional-reasoning keep hedged (Stoic views); should-statements, personalisation, all-or-nothing-thinking DROPPED. Dose FC-026 (SeRenE course) + FC-011. → writer.
- `gratitude-practice` fact-check done, gates pass: social-comparison DROPPED (FC-044). Dose FC-029 (trial protocols span) + FC-030/022. → writer (targets empty).
- `negative-visualisation` fact-check done, gates pass: trying-to-control-the-uncontrollable keep hedged (Stoic view). Dose FC-022 + FC-023 (package, same as evening-review). → writer.
- `evening-review` critic round 1 REVISE (3 wording fixes) → back to writer.
- ⚠️ Practice gaps now: all-or-nothing-thinking (CR + EI dropped), should-statements (SC + EI dropped). personalisation and social-comparison still have view-from-above as a candidate (not built yet). Asked owner.
- **Owner decision (2026-12-06):** all-or-nothing-thinking and should-statements gaps → one targeted search each first (psychology + mindfulness/philosophy), then owner chooses (add to an unbuilt practice, build new, or accept). Queued for a free slot, with `mastery-experiences` research.
- `closeness-conversation` fact-check done (43 claims, every note tagged study/indirect/view/inference), gates pass (I ran them). avoidant-attachment keep hedged (emerging, FC-009 + limits). Dose FC-039. My defaults: keep the link (the owner built this item for that gap), Buddhist right speech only as a labelled parallel. → writer.
- `behavioural-experiments` written, lint PASS → critic round 1. `evening-review` round-1 fixes done → critic round 2.
- tiers.yaml suggestions not applied (each needs care): 10.1525 (UC Press) as T1; accesstoinsight.org author books as T2; OUP chapter sub-prefixes as T2.
- `evening-review` critic round 2 PASS → owner review. Started `mastery-experiences` research.
- Owner approved and `./kp approve`d `evening-review` (v2, targets shame-and-guilt hedged). Practices done: 8/17.
- `examining-impressions` written, lint PASS → critic round 1. `gratitude-practice` written (targets empty), lint PASS → critic round 1. `behavioural-experiments` round-1 fixes done → critic round 2.
- Rule learned: tell every agent to write scratch files ONLY in the session scratchpad (two writers left scratch scripts in knowledge_pipeline/; I moved them).
- `behavioural-experiments` critic round 2: one phrase (FC-020 "in treatment" → "clinical-level low mood"); I fixed it, lint PASS → owner review. Started the all-or-nothing-thinking + should-statements gap searches.
- `gratitude-practice` critic round 1 REVISE (dose 5-min wording, step 7 as suggestion, plain words) → writer. `examining-impressions` critic round 1 REVISE (add FC-031 claim behind steps 1 and 6) → writer.
- Owner approved and `./kp approve`d `behavioural-experiments` (v1, new; targets safety-behaviours, catastrophising, mind-reading). Practices done: 9/17. `closeness-conversation` written, lint PASS → critic round 1.
- `negative-visualisation` critic round 1: 2 phrase fixes (FC-028, FC-034) + optional obstacle wording; I fixed them, lint retrying (Crossref 429). `examining-impressions` fixes done → critic round 2. `gratitude-practice` fixes done → critic round 2. Started `savouring` research.
- `examining-impressions` critic round 2 PASS → owner review.
- `negative-visualisation` lint PASS after retry → owner review. `gratitude-practice` critic round 2 PASS → owner review.
- `closeness-conversation` critic round 1 REVISE (example questions in steps 4–5; FC-011 wording; FC-012 phrase; 'each question you take on') → writer. Started `view-from-above` research.
- Owner approved and `./kp approve`d `examining-impressions` (v2), `negative-visualisation` (v2), `gratitude-practice` (v2, no targets). Practices done: 12/19.
- `closeness-conversation` round-1 fixes done (example questions — 5 of 6 recalled from memory, critic asked to verify against Aron's list) → critic round 2.
- `closeness-conversation` critic round 2 PASS (all 6 example questions verified against the Greater Good copy of Aron's list); I applied the optional step-4 how_long tweak, lint PASS → owner review. Started `values-clarification` research (full build).
- Owner approved and `./kp approve`d `closeness-conversation` ("Opening up a little at a time", v1, new; targets avoidant-attachment hedged). avoidant-attachment gap closed. Practices done: 13/19.
- `closeness-conversation` approve committed (ac47f029); the approve script printed all checks then hung on exit — I stopped it after confirming publish + seed file (watch for this again).
- Gap searches done (`items/all-or-nothing-thinking/practice-gap-search.md`, `items/should-statements/practice-gap-search.md`): no tested self-help practice for either; researcher and I recommended accepting both.
- **Owner decision (2026-12-06):** build new practices anyway, same approach as the avoidant/helplessness builds: `shades-of-grey` (all-or-nothing-thinking, maybe perfectionism) and `musts-to-preferences` (should-statements; must carry should-statements FC-013 and FC-017; no Seneca "ought not"). Briefs written. `shades-of-grey` research started; `musts-to-preferences` queued.
- `savouring` research done (no links; no dose comparison) → fact-check.
- `urge-surfing` research done (R-15 to R-30): experiential-avoidance keep hedged; procrastination and safety-behaviours drop (safety-behaviours covered by behavioural-experiments). No tested dose. Researcher added 2 CONTAINER domains to tiers.yaml. → fact-check.
- `view-from-above` research done (R-15 to R-32): trying-to-control keep hedged; social-comparison hedged at most or drop; personalisation drop (⚠️ would leave personalisation with no practice; social-comparison weak). No tested dose. Researcher added 3 CONTAINER domains to tiers.yaml. → fact-check.
- `mastery-experiences` research done ("Small wins"; 39 claims tagged; learned-helplessness keep hedged on conditions — lab analogues only; counter-evidence included; no tested dose). Researcher added hbr.org as T4 to tiers.yaml. → fact-check. `musts-to-preferences` research next free slot.
- `savouring` fact-check done (FC-025 to FC-042), gates pass (I ran them). targets [] . Dose FC-025 (trials used… no dose comparison). My defaults: drop step 9 (walk) — only a hedged 'a walk is a good time to try it' (FC-030); rewrite step 6 as a plain look-back without the Hurley & Kwon attribution (FC-002/003/009); keep the look-ahead step hedged as one small study (FC-027). → writer at next free slot. Started `musts-to-preferences` research.
- `urge-surfing` fact-check done (FC-026 to FC-046), gates pass (I ran them). experiential-avoidance keep hedged; procrastination and safety-behaviours dropped (no gap). Dose FC-027 + FC-028 (studies used ~5–6 min per urge for ~a week; the one fully described study found no effect). Hunger not_when dropped (no source). → writer at next free slot. `savouring` → writer.
- `values-clarification` research done (27 claims; 2026 review of 50 RCTs read as abstract only — PDF download was blocked by permissions). Brief candidates bad-faith, experiential-avoidance, people-pleasing: researcher keeps EA, keeps people-pleasing and bad-faith hedged (dropping defensible). Researcher added 3 domains to tiers.yaml. → fact-check at next free slot. `urge-surfing` → writer.
- Owner allowed downloading the Napier & Mangat 2026 PDF; the publisher (tandfonline) serves a bot-check page to scripts, so I did not work around it — asked the owner to save the PDF from a browser into the scratchpad. `values-clarification` → fact-check (told to check that path).
- `view-from-above` fact-check done (FC-022 to FC-041), gates pass (I ran them). trying-to-control keep hedged (Stoic view); social-comparison DROPPED (FC-040) and personalisation DROPPED (FC-041). Dose FC-022 + FC-023 (one short related lab session; no tested dose). → writer at next free slot. ⚠️ social-comparison and personalisation now have no practice — asked owner.
- **Owner decision (2026-12-06):** social-comparison and personalisation gaps → one focused search each first (like the all-or-nothing / should-statements searches), then owner chooses. Queued after view-from-above writer.
- `savouring` written (7 steps, no walk step, targets []), lint PASS → critic at next free slot. `view-from-above` → writer.
- `urge-surfing` written (7 steps, targets experiential-avoidance hedged), lint PASS → critic at next free slot. `savouring` → critic round 1. Queue: urge-surfing critic, social-comparison/personalisation search, decentering research.
- `shades-of-grey` research done (33 claims; Hoiles 2022 details from the author's thesis (T4): one module of eight, d=1.2 is within-group, 12/17 no reliable change; all-or-nothing keep hedged, perfectionism keep hedged; suggested name "Seeing the shades of grey"). Researcher added 3 CONTAINER domains to tiers.yaml. Spin-off 'responsibility pie chart' could target personalisation — feed into the gap search. → fact-check (queued). `urge-surfing` → critic round 1.
- **Owner decision (2026-12-06):** Napier & Mangat 2026 review — abstract only is fine for now (no PDF); claims resting on it hedged, unseen parts stated. Told the fact-checker.
- `savouring` critic round 1 REVISE (9 wording fixes) → writer. `urge-surfing` critic round 1 REVISE (3 fixes: practice-time wording, start step, heavy-drinking not_when) → writer.
- `mastery-experiences` fact-check done (52 claims, all tagged), gates pass (I ran them). learned-helplessness keep hedged (emerging; lab studies measuring helplessness directly). Dose FC-042 ("no dose has been tested"; 2–4 weeks only as a marked suggestion). My defaults: keep the link (owner built this for that gap). → writer.
- `savouring` fixes done → critic round 2. `view-from-above` written (6 steps, targets trying-to-control hedged), lint PASS → critic at next free slot. `shades-of-grey` → fact-check.
- `savouring` critic round 2 PASS → owner review. `urge-surfing` fixes done → critic round 2.
- Owner approved and `./kp approve`d `savouring` (v2, no targets). Practices done: 14/21.
- `urge-surfing` critic round 2 PASS → owner review. Started social-comparison + personalisation gap search.
- Owner approved and `./kp approve`d `urge-surfing` (v2, targets experiential-avoidance hedged). Practices done: 15/21.
- `view-from-above` critic round 1: 3 small fixes (dose length to match steps, plain words, FC-029 'in conflicts'); I made them, lint PASS → owner review. Started `decentering` research (last practice).
- Owner approved and `./kp approve`d `view-from-above` (v2, targets trying-to-control hedged). Practices done: 16/21.
- `values-clarification` fact-check done (49 claims; S9 abstract only, couldn't be read in full by any legitimate route), gates pass (I ran them). experiential-avoidance keep; people-pleasing keep hedged (theoretical); bad-faith keep hedged (philosophical parallel only). Dose FC-028 (one trial: one session + one action within a week; gone by 3 weeks). My defaults: keep both hedged links (they're the only practice for people-pleasing and bad-faith, and the fact-checker allows them); drop the card-sort step; no "staying in harm" not_when (Zeph's general safety handling). → writer.
- `musts-to-preferences` research done (31 claims; suggested name "Wanting without demanding"; should-statements keep hedged by design; the most direct lab test went against the core idea). Researcher added 2 CONTAINER domains to tiers.yaml. → fact-check.
- `mastery-experiences` written (48 claims, 9 steps each with an evidence label, targets learned-helplessness hedged), lint PASS → critic round 1. Owner asked whether research covers all three domains: five practices (behavioural-activation, cognitive-reappraisal, self-compassion, affect-labelling, gratitude-practice) were researched mostly psychology-only — offered a philosophy/mindfulness pass (one combined search first); awaiting owner.
- **Owner decision (2026-12-06):** the cross-domain pass on the five psychology-only practices is deferred to a new issue: `.scratch/understand-reflect-act/issues/16-practice-cross-domain-pass.md` (needs-triage). From now on every brief asks for all three domains.
- social-comparison + personalisation gap searches done (`items/social-comparison/practice-gap-search.md`, `items/personalisation/practice-gap-search.md`). social-comparison: real but social-media-only evidence (Mikami 2025 RCT, n=393: feed-curation tutorial and breaks cut comparing; upward habit unchanged) → researcher suggests a thin new practice "Tuning your feed" or accept. personalisation: nothing clears the bar (responsibility pie chart untested) → accept, or a theoretical-only "Sharing out the blame". Asked owner.
- **Owner decisions (2026-12-06):** social-comparison → build NEW practice `tuning-your-feed` (social-media only, emerging; brief written). personalisation → gap ACCEPTED as a known exception (keeps the dichotomy-of-control concept; the final `./kp items --gaps` check must allow it).
- Deferred cross-domain issue renumbered 11 → 16 (owner: main already has 11–15).
- `mastery-experiences` critic round 1 REVISE (6 fixes: mechanism vs FC-006, step 2 and 8 labels, FC-039 comparison, parallel labels, plain words) → writer. Started \`tuning-your-feed\` research.
- `shades-of-grey` fact-check done (47 claims; Hoiles thesis read and allowed alongside the T1 abstract; CPQ didn't beat waitlist), gates pass (I ran them). all-or-nothing keep hedged (emerging); perfectionism keep hedged (weaker). Dose FC-040. My defaults: keep both links (owner built this for the gap; fact-checker allows); keep FC-046 as its own inference-marked not_when; Aristotle precision lead → spin-offs batch. → writer.
- `mastery-experiences` critic round 2 PASS → owner review.
- Owner approved and `./kp approve`d `mastery-experiences` ("Small wins", v1, new; targets learned-helplessness hedged). learned-helplessness gap closed. Practices done: 17/22.
- `values-clarification` critic round 1 REVISE (3 fixes + I added: plain words for 'trauma symptoms') → writer.
- `values-clarification` fixes done (+ I plain-worded FC-019) → critic round 2. `shades-of-grey` written, lint PASS → critic round 1.
- `musts-to-preferences` fact-check done (50 claims), gates pass (I ran them). should-statements keep hedged (fit by design; carries FC-025/026). Dose FC-048. My defaults: keep the link (owner built for the gap); keep FC-044 as a marked caution; name "Wanting without demanding" (researcher's suggestion; owner can rename at approval). → writer.
- `decentering` research done (32 claims; lab effects strong but short-lived; chatbot trial null; "I'm having the thought that…" raised believability in one test). rumination keep, catastrophising and emotional-reasoning keep hedged, intolerance-of-uncertainty drop. → fact-check.
- `values-clarification` critic round 2 PASS → owner review.
- Owner approved and `./kp approve`d `values-clarification` (v2 over the seed; targets experiential-avoidance, people-pleasing hedged, bad-faith hedged). people-pleasing and bad-faith now have a practice. Practices done: 18/22.
- `shades-of-grey` critic round 1 REVISE (7 text fixes: full evidence sentence, FC-013 caveat, no whole-person rating, step 3 label, myth wording, plain words, drop 'both/and' alias) → writer.
- `tuning-your-feed` research done (Mikami 2025 read in full: tutorial = 3 modules over 6 weeks, mute/unfollow + active engagement; comparing on social media fell, tutorial d=0.31; self-rating vs others unchanged; one unreplicated trial). social-comparison keep hedged (emerging). → fact-check.
- `shades-of-grey` round-1 fixes done (alias 'both/and thinking' removed — it names the DBT spin-off) → critic round 2.
- `shades-of-grey` critic round 2 PASS → owner review.
- Owner approved and `./kp approve`d `shades-of-grey` ("Seeing the shades of grey", v1, new; targets all-or-nothing-thinking and perfectionism, both hedged). all-or-nothing gap closed. Practices done: 19/22.
- `musts-to-preferences` written ("Wanting without demanding", 48 claims, 9 labelled steps, targets should-statements hedged), lint PASS → critic round 1.
- `musts-to-preferences` critic round 1 REVISE (dose time vs steps, 'common belief' wording, plain words) → writer. Spin-offs batch file being gathered (`knowledge_pipeline/batches/2026-12-06-spin-offs.md`).
- Spin-offs batch written: `knowledge_pipeline/batches/2026-12-06-spin-offs.md` (61 concepts, 73 practices, merged and overlap-checked; placeholders for decentering and tuning-your-feed).
- `musts-to-preferences` round-1 fixes done (+ I reworded the FC-008 limitation's "common belief") → critic round 2.
- `decentering` fact-check done (55 claims; independent Buddhist readings added; chatbot trial null), gates pass (I ran them). rumination keep hedged; catastrophising and emotional-reasoning keep hedged by the idea; intolerance-of-uncertainty drop. Dose FC-033 (studies used… no best dose). "Real unfairness is just a thought" caution has no source (FC-049 DO NOT USE) — left out; FC-022 covers real problems in general. → writer.
- `musts-to-preferences` critic round 2 PASS → owner review.
- Owner approved and `./kp approve`d `musts-to-preferences` ("Wanting without demanding", v1, new; targets should-statements hedged). should-statements gap closed. Practices done: 20/22.
- `tuning-your-feed` fact-check done (46 claims; tutorial comparing result survives multiple-test correction, checked in the PDF), gates pass (I ran them). social-comparison keep hedged (emerging). Dose FC-040. My defaults: keep the link; step 4 (muditā) optional and marked as a view; break stays an optional step (its own practice goes to spin-offs). → writer.
- `decentering` written (53 claims, 7 steps, targets rumination/catastrophising/emotional-reasoning hedged), lint PASS → critic round 1.
- `tuning-your-feed` written (42 claims, 7 labelled steps, targets social-comparison hedged), lint PASS → critic round 1.
- `decentering` critic round 1 REVISE (6 text fixes, see critique.md) — left for the next session (HANDOFF 2 updated).
- `tuning-your-feed` critic round 1 REVISE (3 small fixes, see critique.md) — left for the next session (HANDOFF 2 updated). No agents running at session end.

### 2026-12-06 — resumed from HANDOFF 2
- Made both items' round-1 fixes myself (python edit), lint PASS. FC-039 in decentering reworded to one chocolate study (no new source).
- `tuning-your-feed` critic round 2 PASS; owner approved; `./kp approve` done (63 items published). 62 of 63 approved.
- `decentering` critic round 2 REVISE (FC-020/FC-025 "non-clinical" → "adults not in treatment"), round 3 PASS; owner approved; `./kp approve` done. **All 63 of 63 approved.** Next: closing steps in HANDOFF 2.
- Spin-offs batch: decentering and tuning-your-feed lists merged (placeholders gone; 64 concepts, 76 practices).
- `./kp items --gaps`: personalisation (accepted) AND intolerance-of-uncertainty (no practice: breathing-space and decentering both dropped it at fact-check; missed earlier). **Owner (2026-12-06): accept intolerance-of-uncertainty as a second gap for issue 02**; filling it goes into new issue 17 (`17-spin-offs-and-practice-gaps.md`, needs-triage), which also holds the spin-off picks and the held-back extra links.
- **Gate evidence (2026-12-06):**
  - `./kp lint --offline <all 63>`: 63 PASS, exit 0. Full online lint (Crossref) `./kp lint <all 63>`: 63 PASS, exit 0; 10 WARN only (year/author differs from Crossref: online-first vs print year, reprints, name spelling — akrasia, anxious-attachment, body-scan, impostor-phenomenon, non-attachment, people-pleasing, perfectionism, rejection-sensitivity, savouring, should-statements).
  - Load into an empty throwaway DB (migrate + `load_approved_knowledge`): added 63, 0 errors; 63 published, 77 links, 0 items with 2+ published, 0 items without one; second run 63 unchanged.
  - Load on top of a copy of the main stack's DB (50 published, 12 retired before): added 63; after: 63 published, 62 retired (all 50 old versions retired), 77 links; second run unchanged. Throwaway DBs dropped.
  - `./kp items --gaps`: personalisation and intolerance-of-uncertainty only (both accepted, see above).

## Completion

- Completed: 2026-12-06
- Issue 07's 0-origins note from this branch was dropped in the merge with main; main's archived 07 rule holds (owner, 2026-12-06): with no close route, Zeph asks openly without suggesting a cause.
- Commit: 0a5625e7 (status change); recorded in the next commit
