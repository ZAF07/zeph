# Case note for issue 22: a promised follow-up lost to stage turns

A second prod case for [22-stage-planner-not-now-hands-to-casual.md](22-stage-planner-not-now-hands-to-casual.md). Found 11 Dec 2026 (prod read only; developer logs from `docker logs zeph-backend-1`).

User: Fauziah, `cd2148a8-3395-4e64-b7da-d4f60d347fa2`. Due Journey: `1203bfad-47aa-4f00-9989-3b8a018316b0` (Understand, Validate, about closeness with dogs).

## What happened

- **10 Dec, 11:35–11:53 SGT (late morning; her time zone is Asia/Singapore):** after the Journey turns, the User opened up about a painful family topic. The Director made those turns Casual ("struggling, listen"). The User asked to continue the next day, and Zeph agreed.
- **End of that Conversation:** Zeph saved it as a Curiosity (`25bcb7e4-6772-45e1-b28f-e5fcedfc7ff1`, due 11 Dec, high sensitivity). No Journey covers this topic.
- **11 Dec morning:** Zeph never brought it up across three Conversations. The Curiosity is still `waiting`, never raised.

## Why it happened

| Time (SGT) | Step | What it did |
|---|---|---|
| 07:30 | Check-in (call 6929) | Was shown the Curiosity, but picked an older, lighter one about a dog with cancer. |
| 07:57, 08:05, 08:59 | Director (6932, 6939, 7001) | At each calm opening it picked the due dog Journey, as its rules say. |
| same turns | Understand Stage Planner (6933, 6940, 7002) | Each time it planned "not the moment to return to the Validate question… keep it light", with no Journey content, and still made a stage reply. **This is issue 22's pattern.** It also never sees Curiosities, so it could not raise the waiting one. |
| 08:38, 08:39 | Casual Planner (6959, 6966) | Its input said "open Curiosities: None". The Curiosity pace rule hid it (see below). |

**Pace rule detail:** `_pace_allows` in `src/companion/core/curiosities.py` (around line 920) counts replies since the last raised Curiosity by counting **Casual Plans** (`casual_plans.count_since`). Stage replies make no Casual Plan, so they don't count. The Check-in raised a Curiosity at 07:30, and the next three replies were stage replies, so they counted as zero. The count was 0, then 1, against the 3 needed (balanced directness).

## Why issue 22 fixes most of it

With issue 22, the three "not now" stage turns go to the Casual Planner instead:

1. **The Casual Planner sees Curiosities.** The Stage Planner doesn't. The waiting Curiosity becomes something the reply can raise.
2. **Those turns make Casual Plans,** so they count toward the pace rule. The pace would have allowed Curiosities again by the 4th reply (08:39), instead of hiding them all morning.
3. **The dog Journey is passed on as the Held Journey,** so the Casual Planner knows it is waiting and can pick freely between the two.
4. **The logs tell the truth:** these turns show as Casual with the "not now" reason, not as Understand / Validate.

## What issue 22 does not fix (out of scope, for the owner to decide)

- **The pace counter itself:** stage replies still don't count as replies. Raise this as a separate bug, so issue 22 doesn't grow.
- **The Casual Planner may still skip a painful topic.** "It's sensitive" is an allowed reason to leave a Curiosity out. Nothing marks "the User asked to continue this" as a promise to keep. That is a design question.
- **Check-in input wording:** "Recent Check-ins: skipped" was read as the User ignoring Zeph. Those were Zeph's own skips.

## Suggested addition to issue 22's acceptance criteria

- [ ] A test (scripted model): a waiting Curiosity, a Due Journey picked at an opening, and the Stage Planner says not now. The turn goes to the Casual Planner, and the Casual Planner's input lists the Curiosity once the pace allows.
