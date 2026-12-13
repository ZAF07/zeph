# 10 — Fill in every other item

Status: completed
Type: task
Track: C
Blocked by: 09
Grill: Q12, Q13, Q14
PRD stories: 65

## Parent

`.scratch/journey-manager/PRD.md`

## What to do

The owner runs this in Claude Code in `knowledge_pipeline/`, one batch at a time, when they have time. It doesn't block 07 or release.

- "Add guidance to the next batch": the "add to an existing item" mode (09) takes the next ~10 items without the new fields, writer then critic, and shows the owner only the new fields side by side.
- The owner approves the batch or sends items back. Approved items are committed and ship on the next deploy.
- About 8 batches for the other ~83 items. Constructs and mechanisms first (Formulations rest on them), then concepts, then practices.

## Acceptance criteria

- [x] Every approved item has `examples` and `look_alike_questions` (`./kp lint` passes on all items; run `--offline` first)
- [x] Batches and what was sent back listed under Comments

## Comments

### How the batches run (13 Dec 2026)

- Plan: `knowledge_pipeline/batches/2026-12-13-examples-and-look-alikes.md` (8 batches, 83 items: constructs and mechanisms first, then concepts, then practices).
- Per batch: writer agents (add mode, item-writer.md) → critic agents (add mode, checks 22–23 only, max 3 rounds) → `./kp added` (hard gate, exit 0) → owner sees only `./kp added`'s side-by-side output → `./kp approve` → commit.
- The worktree database was migrated once (the app's `migrate`) so `./kp approve` could publish locally; before that the writers' `./kp added` fell back to "no database".
- From batch 4 on, the owner gave standing approval ("assume I approve all batches unless there really is something for me to look at", 13 Dec). Batches 4–8 are approved by that, with anything worth the owner's eye listed below.

### Batch 1 — 11 constructs (owner approved; commit 3ba54b38)

anxious-attachment, contingent-self-worth, fear-of-failure, harmonious-and-obsessive-passion, impostor-phenomenon, intolerance-of-uncertainty, loneliness, need-for-autonomy, people-pleasing, perfectionism, self-concept-clarity.

Sent back by the critic (round 1 → all PASS by round 2; perfectionism passed round 1):
- Good replies adding what the person never said or the item doesn't hold (impostor "worry before / relief", passion "going anyway brings relief", self-concept-clarity "a role held that long", contingent-self-worth "one year of work").
- A reason belonging to a neighbouring item (anxious-attachment "a sign they matter less" → this item's fear of being left).
- Limitations ignored (intolerance-of-uncertainty: a health scare is a normal reaction; loneliness: room for low mood; need-for-autonomy: a controlling partner is a real situation).
- Questions assuming a feeling (people-pleasing "what made it hard to say no").
- Two examples in the same kind of situation (anxious-attachment, two romantic partners); repeated closing lines.
- Look-alike questions offering one side only (impostor: "mixed or hard going" added; neuroticism question made even).
- Owner's notes: none.

### Batch 2 — 2 constructs, 9 mechanisms (owner approved; commit 4d8983ad)

self-silencing, shame-and-guilt, all-or-nothing-thinking, bad-faith, catastrophising, emotional-reasoning, emotional-suppression, experiential-avoidance, giving-to-avoid-conflict, keeping-score, labelling.

Sent back (round 1: 10 of 11; all PASS in round 2):
- Look-alike questions whose opening word didn't match the options ("Where" → "Who"), that couldn't tell the two apart (all-or-nothing vs a real two-way choice; giving-to-avoid-conflict vs keeping score and a one-sided relationship), or that tested a word mix-up (bad-faith vs dishonesty → replaced with the absurd, from limitation 9).
- A good reply using the item's own term ("a label like that" → "a verdict like that").
- Evidence asked for one way only (keeping-score's "we over-count our share" dropped; balance checked evenly).
- Repeated "weight of choosing" / "apart from the feeling" lines across examples.
- Owner's notes: none.

### Batch 3 — 10 mechanisms (owner approved; commit 8e086de1)

learned-helplessness, loneliness-loop, personalisation, procrastination-as-mood-repair, rumination, safety-behaviours, scarcity-mindset, self-knowledge-blind-spots, social-comparison, trying-to-control-the-uncontrollable.

Sent back (round 1: all 10; round 2: 5 PASS; round 3: the rest):
- social-comparison: look-alike "inspired rather than deflated" dropped (being inspired is still social comparison), leaving 2 questions.
- scarcity-mindset: used all 3 critic rounds; the critic's last two phrase changes ("often" → "can", "gets harder the longer it goes on" dropped) were applied exactly and checked by hand; flagged to the owner, who approved.
- safety-behaviours: a fear assumed that the person hadn't stated (the user line now states it); every example had ended on the same question.
- personalisation: "cancelled again" shrunk to one evening; a culture question that sent Zeph into the person's past (limitation 1).
- Owner's notes: none. Flagged to the owner and kept: "common"/"often" in three replies that the critic judged the items hold.

### Batch 4 — 12 concepts (standing approval; commit a7ae8dda)

akrasia, amor-fati, amour-propre, assent, authenticity, beginners-mind, communal-and-exchange, equanimity, eudaimonia, golden-mean, i-thou, ideal-self.

Sent back (round 1: 11 of 12; akrasia passed; all PASS by round 2, eudaimonia round 3):
- A thinker's view stated as fact or wrongly (assent: only the first jolt comes by itself; "for some people" hedge was wrong).
- Look-alike questions that couldn't tell the two apart: beginners-mind's "openness to experience" dropped for limitation 10's "a fair reading of a real pattern"; i-thou's empathy question; equanimity's suppression question treated feeling less as the goal.
- Examples that read as a ladder or a verdict (amor-fati: three ways of holding a past turn, "no rush" → "none of these is the one you should be at"; ideal-self ended on self-compassion's friend test → this item's own split).
- Same kind of situation twice (eudaimonia: two weekend-with-friends scenes → one about comparison and approval).
- Nothing needed the owner's eye.

### Batch 5 — 12 concepts (standing approval; commit 2e32a5b5)

impermanence, kinds-of-desire, know-thyself, narrative-identity, non-attachment, not-self, second-arrow, servility-and-self-respect, solitude-and-loneliness, the-absurd, three-kinds-of-friendship, unconditional-self-acceptance.

Sent back (round 1: 9 of 12; narrative-identity, know-thyself, second-arrow passed; all PASS by round 2, three-kinds-of-friendship by a one-line round 3 checked by hand):
- kinds-of-desire: a third look-alike question added for the riskiest one, being short of money for rent, food or bills (limitation 1).
- impermanence: an example too close to not_when ("nothing will ever get better") → an ordinary rough week; a question that pointed to a fixed self.
- the-absurd: Nagel's look-alike reworded with the limitation's own words; all three replies had opened "One way of seeing it".
- unconditional-self-acceptance: misquoted the person; two examples taught the same half of the reason.
- Nothing needed the owner's eye.

### Batch 6 — 9 practices (standing approval; commit 69947586)

affect-labelling, assertive-communication, behavioural-activation, behavioural-experiments, best-possible-self, body-scan, breathing-space, closeness-conversation, cognitive-reappraisal.

Sent back (round 1: all 9; all PASS in round 2):
- Replies crediting someone ("a mindfulness course founder", "some teachers", and a critic's own suggestion "people who teach speaking up") → plain "it's a view rather than something tested". Decided once, used across batches 6–8: no attributions inside replies.
- A training's view stated as fact (assertive-communication); naming a feeling treated as "talking it all out" (affect-labelling, limitation 9).
- breathing-space assumed what the person's app taught; two examples taught the same reason.
- behavioural-activation keeps 2 look-alikes (the others are about the method, not the person's life).
- Nothing needed the owner's eye.

### Batch 7 — 9 practices (standing approval; commit 7c170ac4)

decentering, evening-review, examining-impressions, gratitude-practice, if-then-plans, loving-kindness, mastery-experiences, musts-to-preferences, negative-visualisation.

Sent back (round 1: 8 of 9; gratitude-practice passed; all PASS by round 2, evening-review by a one-line round 3 checked by hand):
- Thinkers and traditions named in replies (Seneca, "the Stoics" ×2, "an old Buddhist view") → "one old view" / "one idea".
- examining-impressions treated a real money worry as all imagined (limitation 5 / not_when) and borrowed the thought record's evidence-weighing move.
- negative-visualisation now checks how raw a past loss still feels before using the idea (applicability); no example near a recent or expected loss.
- musts-to-preferences named the "must" as the cause of panic, which the item forbids.
- Nothing needed the owner's eye.

### Batch 8 — 9 practices (standing approval; commit 81eca54b)

reaching-out, reflected-best-self, savouring, shades-of-grey, signature-strengths, tuning-your-feed, urge-surfing, values-clarification, view-from-above.

Sent back (round 1: all 9; all PASS in round 2):
- Replies crediting "one study" or stating "tends to feel energising" (signature-strengths) → hedged, no attribution.
- reaching-out promised a "pleasant surprise" without allowing a falling-out (the research covers only ties that faded; limitation 3, not_when 1).
- values-clarification treated making their mum proud as not one of their own values (limitation 3: values need not be individual).
- urge-surfing: a second bad reply repeated the first's addiction label; no good reply treats an urge as a sign of a condition.
- savouring: a look-alike question assumed the person keeps good things low-key.
- Nothing needed the owner's eye.

### Done (13 Dec 2026)

**Evidence per criterion**
1. **Every approved item has both fields; lint passes.**
   - All 89 files in `src/companion/seed/approved_knowledge/items/` hold 3 `examples` (3 different Moves) and 2–4 `look_alike_questions`.
   - `./kp lint --offline` on all 89: 89 PASS, exit 0 (re-run after the review fixes too).
   - Each of the 83 changed seed files equals origin/main as parsed JSON except `version.examples`, `version.look_alike_questions` and `approval.approved_at` (script check, and both code reviews). No source or DOI changed in this issue.
   - The online `./kp lint` (Crossref DOI check) on all 89 started at 16:58 and was still running at merge time; its result is recorded below once it ends.
2. **Batches and what was sent back:** under Comments, batches 1–8, each with its commit.

**`/run` (worktree backend on port 8020, database on 5452)**
- Backend rebuilt and started after the rebase onto main (with issue 11): healthy; the start-up loader read all 89 approved files ("unchanged"); no errors in the log.
- SQL: 89 published versions, 89 with 3 examples, 89 with 2–4 look-alikes (min 2, max 4).
- Read through the app's own `PostgresKnowledgeBaseRepository` inside the backend container: 89 published entries; `current_versions_of` the 72 retired versions read 72 entries, all with both fields (the read that breaks on a missing key).
- 72 new versions over an old one; all 72 keep the old fit time (`fit_changed_at < published_at`), so no User's Patterns are checked again. The 11 batch-1 items are v1 locally only because this worktree's database was empty when batch 1 was approved; in production each of the 83 becomes one new version.
- Issue 11's `format_knowledge_for_understand_planner` shows "Examples (the shape of a Move…)" and "Look-alike questions" for items of every type (people-pleasing, rumination, equanimity, urge-surfing).

**Code review (two axes)**
- Standards: three good replies credited research ("Researchers think", "In studies", "a small hint") against item-craft's "no 'studies show'" → reworded as hedged views, re-checked and re-approved (v3). A search of every good reply for study or research wording found no others. Pre-rebase commit hashes in Comments fixed.
- Spec: no scope creep, no wrong data; batch 8 notes added.

**Full suite after the rebase (one run):** 3789 passed in 10 min, exit 0.

**Caveat (local only):** the worktree backend loads the dev-only knowledge seed (`LOAD_KNOWLEDGE_SEED=true`), which stores two DOIs the pipeline already holds in a different letter case, so `./kp approve` here reports "2 duplicate source DOIs". Production never loads that seed; this issue doesn't touch it.

**Production** gets all 83 items on its next deploy: each becomes one new published version with its fit unchanged.

## Completion

- Completed: 2026-12-13
- Commit: cd81b29e (merge into main: "Merge journey-manager issue 10: every other knowledge item gains examples and look-alike questions")
- Branch commits (`worktree-journey-manager-10-fill-items`):
  - 3ba54b38 Issue 10: batch 1 approved (11 constructs gain examples and look-alike questions); batch plan
  - 4d8983ad Issue 10: batch 2 approved (2 constructs, 9 mechanisms gain examples and look-alike questions)
  - 8e086de1 Issue 10: batch 3 approved (10 mechanisms gain examples and look-alike questions)
  - a7ae8dda Issue 10: batch 4 approved (12 concepts gain examples and look-alike questions, owner's standing approval); batches 1-3 noted in the issue
  - 2e32a5b5 Issue 10: batch 5 approved (12 concepts gain examples and look-alike questions, owner's standing approval)
  - 69947586 Issue 10: batch 6 approved (9 practices gain examples and look-alike questions, owner's standing approval)
  - 7c170ac4 Issue 10: batch 7 approved (9 practices gain examples and look-alike questions, owner's standing approval)
  - 81eca54b Issue 10: batch 8 approved (last 9 practices gain examples and look-alike questions, owner's standing approval); all 89 items now hold both fields; batches 4-7 noted in the issue
  - b0271ba6 Issue 10: review fixes (no research credits in three good replies, per item-craft; batch 8 notes and post-rebase hashes in the issue)
  - 93c3d3f9 Issue 10: completed and archived with evidence; CONTEXT.md and ADR-0051 record every item holding examples and look-alike questions
- Full suite after the rebase (one run): 3789 passed, exit 0.
- Production gets all 83 items on its next deploy (the backend loads approved knowledge on start); each becomes one new published version, its fit unchanged.
- Online `./kp lint` (with the Crossref DOI check) on all 89 items, finished after the merge: 89 PASS, exit 0. 14 WARNs, all about source details (a year or an author's spelling differing from Crossref's) on sources this issue didn't touch.
