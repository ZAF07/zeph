# 10 — Fill in every other item

Status: in-progress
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

- [ ] Every approved item has `examples` and `look_alike_questions` (`./kp lint` passes on all items; run `--offline` first)
- [ ] Batches and what was sent back listed under Comments

## Comments

### How the batches run (13 Dec 2026)

- Plan: `knowledge_pipeline/batches/2026-12-13-examples-and-look-alikes.md` (8 batches, 83 items: constructs and mechanisms first, then concepts, then practices).
- Per batch: writer agents (add mode, item-writer.md) → critic agents (add mode, checks 22–23 only, max 3 rounds) → `./kp added` (hard gate, exit 0) → owner sees only `./kp added`'s side-by-side output → `./kp approve` → commit.
- The worktree database was migrated once (the app's `migrate`) so `./kp approve` could publish locally; before that the writers' `./kp added` fell back to "no database".
- From batch 4 on, the owner gave standing approval ("assume I approve all batches unless there really is something for me to look at", 13 Dec). Batches 4–8 are approved by that, with anything worth the owner's eye listed below.

### Batch 1 — 11 constructs (owner approved; commit 67901680)

anxious-attachment, contingent-self-worth, fear-of-failure, harmonious-and-obsessive-passion, impostor-phenomenon, intolerance-of-uncertainty, loneliness, need-for-autonomy, people-pleasing, perfectionism, self-concept-clarity.

Sent back by the critic (round 1 → all PASS by round 2; perfectionism passed round 1):
- Good replies adding what the person never said or the item doesn't hold (impostor "worry before / relief", passion "going anyway brings relief", self-concept-clarity "a role held that long", contingent-self-worth "one year of work").
- A reason belonging to a neighbouring item (anxious-attachment "a sign they matter less" → this item's fear of being left).
- Limitations ignored (intolerance-of-uncertainty: a health scare is a normal reaction; loneliness: room for low mood; need-for-autonomy: a controlling partner is a real situation).
- Questions assuming a feeling (people-pleasing "what made it hard to say no").
- Two examples in the same kind of situation (anxious-attachment, two romantic partners); repeated closing lines.
- Look-alike questions offering one side only (impostor: "mixed or hard going" added; neuroticism question made even).
- Owner's notes: none.

### Batch 2 — 2 constructs, 9 mechanisms (owner approved; commit acdcf661)

self-silencing, shame-and-guilt, all-or-nothing-thinking, bad-faith, catastrophising, emotional-reasoning, emotional-suppression, experiential-avoidance, giving-to-avoid-conflict, keeping-score, labelling.

Sent back (round 1: 10 of 11; all PASS in round 2):
- Look-alike questions whose opening word didn't match the options ("Where" → "Who"), that couldn't tell the two apart (all-or-nothing vs a real two-way choice; giving-to-avoid-conflict vs keeping score and a one-sided relationship), or that tested a word mix-up (bad-faith vs dishonesty → replaced with the absurd, from limitation 9).
- A good reply using the item's own term ("a label like that" → "a verdict like that").
- Evidence asked for one way only (keeping-score's "we over-count our share" dropped; balance checked evenly).
- Repeated "weight of choosing" / "apart from the feeling" lines across examples.
- Owner's notes: none.

### Batch 3 — 10 mechanisms (owner approved; commit fb601c40)

learned-helplessness, loneliness-loop, personalisation, procrastination-as-mood-repair, rumination, safety-behaviours, scarcity-mindset, self-knowledge-blind-spots, social-comparison, trying-to-control-the-uncontrollable.

Sent back (round 1: all 10; round 2: 5 PASS; round 3: the rest):
- social-comparison: look-alike "inspired rather than deflated" dropped (being inspired is still social comparison), leaving 2 questions.
- scarcity-mindset: used all 3 critic rounds; the critic's last two phrase changes ("often" → "can", "gets harder the longer it goes on" dropped) were applied exactly and checked by hand; flagged to the owner, who approved.
- safety-behaviours: a fear assumed that the person hadn't stated (the user line now states it); every example had ended on the same question.
- personalisation: "cancelled again" shrunk to one evening; a culture question that sent Zeph into the person's past (limitation 1).
- Owner's notes: none. Flagged to the owner and kept: "common"/"often" in three replies that the critic judged the items hold.
