# 02 — Re-run existing knowledge with the new fields (release gate)

Status: claimed
Track: owner (with a pipeline agent)
Blocked by: 01

## Parent

`../PRD.md`: "Knowledge pipeline", Further Notes; user stories 98–100. `../GRILL.md`: D5 (split rule), D15, D23.

## Why

The release must ship with the new fields **filled** for the knowledge already in dev and production, not empty columns. Reflect and Act have nothing to read otherwise.

## What to do

Run in `knowledge_pipeline/` (a Claude Code session opened in that folder), after 01 is merged.

1. **Split review.** For each `concept` item, decide whether it holds a causal "why" to split out as a new `mechanism` item, or should be retyped. Starting list: `bad-faith` (retype), `second-arrow`, `kinds-of-desire`, `non-attachment`, `dichotomy-of-control` (seeded). The owner decides each; record it below. An item's type is on `knowledge_items`, so retyping is a data change the owner decides how to make.
2. **Links.** For every construct and mechanism, at least one linked concept (`pairs_with`) and one linked practice (`targets`). Where none exists, `find-items` proposes new items.
3. **Re-run** every existing item through `build-item` so it gets a new version with its per-type fields and links. Owner reviews and approves each (`./kp approve`).
4. **Gate:** every published item has every field its type requires; every link resolves. `./kp lint` clean on all items.

## Acceptance criteria

- [ ] Split decisions recorded for every concept item
- [ ] Every published item has a new version with its type's fields filled to the minimum depth (`./kp lint` output)
- [ ] Every construct and mechanism has at least one `pairs_with` concept and one `targets` practice
- [ ] Approved knowledge loads into a fresh worktree database with no errors, and old versions are retired (Formulations keep their pinned version)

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

## Plan (owner agreed, 2026-12-06)

1. One link map (concept `pairs_with`, practice `targets`) for all constructs and mechanisms, reviewed once; `find-items` only for gaps.
2. Light re-run: research and fact-check only the new fields' evidence on top of the existing ledger; then writer, critic, lint.
3. Owner review in groups of 8–10, linked items together.
4. The 10 seeded items get an `items/<slug>/` folder from their database text first.

## Link map (owner agreed, 2026-12-06)

Writer and critic still drop any link the research doesn't support.

| Construct / mechanism | Concept (`pairs_with`) | Practice (`targets`) |
|---|---|---|
| all-or-nothing-thinking | golden-mean | examining-impressions, cognitive-reappraisal |
| anxious-attachment | gap | self-compassion, loving-kindness |
| avoidant-attachment | gap | affect-labelling, self-compassion |
| bad-faith | the-absurd | values-clarification, evening-review |
| catastrophising | dichotomy-of-control | examining-impressions, cognitive-reappraisal, decentering |
| emotional-reasoning | beginners-mind, equanimity | examining-impressions, affect-labelling, decentering |
| emotional-suppression | second-arrow | affect-labelling, cognitive-reappraisal |
| experiential-avoidance | second-arrow, non-attachment, equanimity | urge-surfing, body-scan, values-clarification, behavioural-activation |
| impostor-phenomenon | dichotomy-of-control | self-compassion |
| intolerance-of-uncertainty | impermanence, dichotomy-of-control, the-absurd | breathing-space, decentering |
| learned-helplessness | dichotomy-of-control | behavioural-activation |
| mind-reading | beginners-mind | examining-impressions |
| people-pleasing | golden-mean | values-clarification, self-compassion |
| perfectionism | golden-mean, dichotomy-of-control | self-compassion |
| personalisation | dichotomy-of-control | examining-impressions, view-from-above |
| procrastination-as-mood-repair | gap | self-compassion, behavioural-activation, urge-surfing |
| rejection-sensitivity | gap | loving-kindness, self-compassion |
| rumination | impermanence, non-attachment, second-arrow | decentering, breathing-space, behavioural-activation |
| safety-behaviours | dichotomy-of-control | urge-surfing (weak), gap |
| shame-and-guilt | gap | self-compassion, evening-review |
| should-statements | amor-fati, dichotomy-of-control | examining-impressions, self-compassion |
| social-comparison | kinds-of-desire, eudaimonia | gratitude-practice, view-from-above |
| trying-to-control-the-uncontrollable | dichotomy-of-control | negative-visualisation, view-from-above |

No links: `savouring`, `three-kinds-of-friendship` (no clear fit). Gaps go to `find-items`.

## Comments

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
