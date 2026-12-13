# 05 — Moves for each Understand state

Status: completed
Type: feature
Track: A
Blocked by: 03, 04
Grill: Q5 (Explain openly), Q6
PRD stories: 1–5, 22, 24

## Parent

`.scratch/journey-manager/PRD.md`

## What to build

- **New Moves** (Admin-managed rows): Observe, Synthesise, Explain, Challenge, Conclude, with "when it fits" and "how to do it" text; Explain, Challenge set "explains" (04's flag). For Journeys, today's Get curious acts as Ask, Mirror as Observe, Offer a perspective as Explain, Push as Challenge (map them; Casual Moves don't change).
- **Moves per state** (one Admin setting per state, seeded): Get context (Ask, Observe, Explain, Reframe); Share (Synthesise, then the permission ask); Explore it together (Explain, Reframe, Challenge, Observe, Synthesise, Ask, plus naming options that could fit); Aware (Conclude). The planner is offered only its state's Moves.
- **Planner prompt rewrite** (Track A owns it): the purpose (help them see it; never collect proof), go with the flow, ask only what is genuinely missing (scope, other groups), use the Journey so far, answer a direct question first, Explain teaches the "why" openly and names the idea only when asked, name options without pushing one (choosing is Act), and the knowledge rule's lines from 04. Use the owner's target example and the friends-group example.
- **Remove for Understand** the "no two question-led replies in a row" rule (ADR-0050): the owner rejected rule lists (ADR-0051). Note under Comments that this makes knowledge-led-replies issue 07 moot for Understand.

## Acceptance criteria

- [x] Each state offers only its Moves to the planner (World test). Evidence: `tests/test_understand_stage_planner.py::test_the_check_moves_each_state_before_planning_and_share_waits_for_the_send` asserts the exact list offered at Get context, Share and Explore it together; run A, B and D below (logged "Moves you may make").
- [x] Challenge is not offered before Share; Conclude only at Aware (World test). Evidence: the same test's exact lists (no Challenge or Conclude at Get context or Share); `tests/test_aware.py::test_aware_with_one_observation_is_supported_and_summed_up_on_the_same_turn` asserts the summary plan leads with Conclude; run B's Aware plan led with Conclude.
- [x] Migration adds the Moves and state settings; an Admin's edits are kept. Evidence: migration 0195 (`0195_moves_per_understand_state.py`, numbered 0193 before the rebase); `tests/test_moves_per_state_migration.py`; run C below (Admin's own "explain" Move and edited Share setting kept); the four state settings load from the seed only where not stored.
- [x] Prompt reloaded with `reload_prompt_unless_edited`; hand-merge steps for prod in the prompt guide. Evidence: 0195 calls it with the previous seed's hash (`99ccdac7…`, checked against origin/main after the rebase); "### 0195: Moves for each Understand state" in `docs/PROMPT_EDITS_AND_DEPLOYS_GUIDE.md`, written against prod's own prompt headings (read-only select); run C logged "Kept the stored understand_stage_planner_prompt".
- [x] `/run`: replay the owner's "never good enough" example and the 11 Dec friends chat in the worktree; paste Zeph's replies under Comments for the owner. Evidence: runs A, B and D below.

## Comments

- 13 Dec 2026: removing the "no two question-led replies in a row" rule for Understand (ADR-0050 → ADR-0051) makes knowledge-led-replies issue 07 (the rule compared with unsent plans) moot. The rule was only ever applied to Understand, so `core/question_rules.py` is deleted and issue 07 is marked `wontfix`.
- Decisions made while building (Claude, obvious):
  - The new Moves would have leaked into Casual (Casual offers every Move a Need doesn't rule out), so each Move gets a **"Journeys only"** flag (Admin-editable, like "Explains"); the five new Moves have it. Casual Moves don't change.
  - "Get curious acts as Ask": the state settings list Get curious; there is no Ask row. Observe, Explain and Challenge are new Journey versions of Mirror, Offer a perspective and Push, which stay as Casual Moves.
  - Aware's Move (Conclude) leads the code-written summary reply, so its "how to do it" reaches the reply.
  - With the question rule gone, the knowledge rule's "only acknowledge" fallback and a Journey question `held` by code can no longer happen, so both are removed.

### 13 Dec 2026: run evidence, for the owner

Worktree backend on this migration, then numbered 0193 and renumbered 0195 at the rebase (fresh database, seed loaded), load-test chat channel, texts posted to `/telegram/webhook`, 15:10 to 15:27 SGT (Asia/Singapore). Real models, **DeepSeek Flash for every step**: the Journey check was swapped from Sonnet to DeepSeek Flash in the worktree database only, as the owner asked for run checks. Run Users are made up, Admin role so `model_calls.content` keeps the planner's full input. Moves offered are read from each planner call's logged input ("Moves you may make").

**A. "Never good enough"** (seeded: a Formulation on contingent self-worth, not shared, so the Journey starts at Get context).

> **Sam:** I feel like I'm never good enough.
> **Zeph:** That's a heavy thing to carry around. And "never good enough" isn't really a report of something that happened — it's a verdict about who you are. Verdicts like that tend to bury the actual thing, so it gets hard to even see what's being judged.
> **Zeph:** Where does it hit hardest for you? And has it been sitting there a while?
> **Sam:** I always compare myself to others.
> **Zeph:** That part is so ordinary it barely counts as a flaw — when there's no clear yardstick for how you're doing, other people quietly become the measure. You don't decide to do it, it just happens.
> **Zeph:** And the sting usually isn't the comparing itself. It's the contrast: stood next to someone doing better, almost everyone rates themselves lower, and that dip can feel like proof of the verdict rather than just a moment.
> **Zeph:** So when you catch yourself doing it, whose life are you usually holding yours up against?
> **Sam:** mostly at work. and my uni friends, they all seem so far ahead
> **Zeph:** Yeah. Both of those are places where progress is visible and countable — titles, who's gone where, who's got the nicer setup. Hard not to keep score when someone's publishing the scoreboard.
> **Zeph:** I've noticed something in what you've told me. Want to hear it? Might be miles off, but it's been sitting with me while you've been talking.
> **Sam:** yeah ok, tell me
> **Zeph:** So — the thing that keeps getting bruised might not be your actual performance. From what you've said you're not falling behind in some obvious way. It's more that your sense of being worth something rests on being ahead of the people around you. And work and your uni friends are exactly where that's measurable, all the time.
> **Zeph:** Which means someone else's win quietly turns your own good thing into not enough. There's always someone further ahead, so it never gets to settle. It's not that you care about doing well — that's normal — it's that the result seems to decide how worthwhile you feel overall.
> **Zeph:** Does that land anywhere near how it feels from the inside?

| Time | State | Moves offered | Plan |
|---|---|---|---|
| 15:10 | Get context | Reframe, Get curious, Observe, Explain | Reframe + Get curious, built on an item |
| 15:11 | Get context | same | Explain + Get curious, built on an item |
| 15:13 | Share | Synthesise | Synthesise: the permission ask |
| 15:14 | Share | Synthesise | Synthesise: says the possible reason after the yes |

Against the target: turn 2 explains from an item, as the target does, though it explains comparison itself and still asks; the target's line ("the problem isn't your performance, but the way you measure your worth") comes at Share, after the yes, almost word for word. Zeph asked before sharing.

**B. The owner's 11 Dec friends chat** (the replay kit's seed: the "snapping when attention falls short" Formulation, shared, so the Journey is at Explore it together; the owner's texts with their real gaps).

> **Sam:** Thanks for the reminder Zeph! ❤️
> **Zeph:** ❤️
> **Zeph:** Ha, and here I was bracing for you to tell me off for nagging. Go on then — that snapping thing, when someone you count on takes what you say in only halfway. Who's it mostly with these days?
> **Sam:** Nah I didn't send anything. I only said thanks for having us and what a nice house blah blah blah to Aly / I guess I'll accept that they're like that / I shouldn't be setting expectations on them / Gotta let them be who they are / And accept them for who they are
> **Zeph:** That's a pretty fair thing to say to someone after they've had you over. "Blah blah blah" is doing a lot of work there though.
> **Zeph:** Four different ways of saying "accept them" in ninety seconds. I don't think that's peace, that's you talking yourself into it. And the fact that a thank-you gets waved off like it's nothing says the sting's still there.
> **Zeph:** What would accepting Aly actually look like — in real terms? Like what do you stop hoping for?
> **Sam:** No no I just meant that I said stuff along those lines
> **Zeph:** Fair enough. Sounds like a proper thank-you, not a dig at me. I'll take that back.
> **Zeph:** But that's sort of the point of the whole thing. Feeling a gap with someone you count on doesn't need anyone to have done anything wrong. It's the small unclear stuff that sets it off, not clear rejection. A clear no you can work with. Half-hearted, hard to read — that's what stings.
> **Zeph:** So the thank-you was fine. And the flatness about Aly can still be real underneath it. Both true.
> **Sam:** I mean I'm still inconclusive on whether I am right or wrong. But that's my conclusion. If you can help then great (since that's what you were built for right)
> **Zeph:** Ha, fair — that is roughly what I'm for. But I'm not handing down a verdict, so don't wait for one.
> **Zeph:** Partly because right/wrong is probably the thing keeping this stuck. It's asking whether you were allowed to want more. It's not asking whether Aly's fine as they are. And those aren't the same question.
> **Zeph:** And it's not expecting everything from Aly or expecting nothing. There's a whole range in there, and no rule outside you settles which one fits. You judge this case, with this friend. Accepting that they're scattered doesn't mean giving up on wanting friends who actually show up.
> **Sam:** I still want it but stopped expecting and reasons are because o lg what I said above
> **Zeph:** That's it then. You still want it, but you've stopped expecting it. Two different things sitting side by side, and the second one is how you keep the first one from hurting.
> **Zeph:** And that's the snap, really. When someone you rely on gives you something thin or half there, it lands as not being wanted rather than as them just being scattered. So you protect yourself the only way that doesn't need anything from them — lower the bar, stop expecting. It keeps the connection, but it goes quiet. Same move, different costume: with Aly it's resignation, with the people who actually get close to you it can come out sharper.
> **Zeph:** Your words, not mine: I still want it but stopped expecting. That's the whole thing in one line.
> **Zeph:** It's on your Dashboard now, under Home, so you can come back to it whenever.
> **Sam:** Yeah / No "relief" haha. Just that I am more clear with my expectations
> **Zeph:** Right — clarity, not relief. I'll take that correction. And honestly it's worth more than relief; relief implies something lifted. You've just got an accurate map of what to expect from Aly and no pretending otherwise.
> **Zeph:** Doesn't mean the wanting's gone, though. You can keep the wish and drop the grip on Aly being the one who fills it. So what is it you still want from a friend like that — plainly, no abstractions?

- Every Explore it together planner call (6) was offered exactly Reframe, Get curious, Observe, Synthesise, Explain, Challenge; no Casual Move, no Conclude.
- Plans: Get curious; Explain + Observe (item); Reframe + Get curious (item); Observe + Get curious; Explain (item); Reframe (item). **3 of 6 asked a question, 4 of 6 were built on a knowledge item** (prod 11–12 Dec: 33 of 33 asked, 2 of 33 used knowledge). No either/or. The 13:11 "right or wrong?" ask was answered first, plainly.
- The Journey check judged Aware at "I still want it but stopped expecting…"; the summary plan led with **Conclude** (`stage_plans.form.lead_move`). The last turn, after the Journey ended, was Casual.
**C. Migration on an existing install** (worktree database, 15:30 SGT, in the backend container): taken back to 0192, the five Journey Moves removed, an Admin-made Move "explain" (own wording) added and `understand_share_moves` edited to Synthesise, Observe; then upgraded. Result: at 0193 (now 0195); Observe, Synthesise, Challenge, Conclude added last with "journeys only" on (Challenge explains); the Admin's "explain" left as written, no tick; `understand_share_moves` still `["Synthesise", "Observe"]`. The stored planner prompt (already the new text) differs from the 0192 seed, so it was kept and the backend logged "Kept the stored understand_stage_planner_prompt … Merge the new seed text into it by hand", as prod will.

- Worth the owner's eye: "I don't think that's peace, that's you talking yourself into it" (15:19) is a sharp read the owner then corrected; and the summary adds a line about it coming out "sharper" with close people, which the User never said in this chat (it is from the seeded Formulation).

**D. Final code, after the review fixes and the rebase** (15:49 SGT, Asia/Singapore; fresh worktree database at 0195, the per-state settings under their final keys `understand_get_context_moves` and so on; DeepSeek Flash for every step). The first two "never good enough" turns:

> **Sam:** I feel like I'm never good enough.
> **Zeph:** That's a heavy thing to carry around. What's been making you feel that way?
> **Sam:** I always compare myself to others.
> **Zeph:** That's such an easy trap to fall into, and it's not a character flaw or a sign something's wrong with you. When there's no clear yardstick for how you're doing, the people around you quietly become the yardstick. And the measuring happens before you've even decided to do it.
> **Zeph:** Where does it hit hardest for you, work or a particular set of people?

Plans: Get curious (no item), then Explain + Get curious built on an item; both calls were offered only Reframe, Get curious, Observe, Explain. Turn 1 now matches the owner's target almost word for word.

**Checks** (after the rebase onto origin/main `ff19826f`): `uv run ruff check .`, `uv run ruff format --check .`, `uv run mypy src` pass; full `uv run pytest`: 3763 passed in 10 min 18 s; Dashboard `pnpm lint`, `pnpm format:check`, `pnpm typecheck`, `pnpm test`: 950 passed.

## Completion

- Completed: 2026-12-13
- Commit: merge c77077c8 (branch commits c89725c3 "Issue 05: Moves for each Understand state", 4ca86a38 review fixes, a0bde55a criteria ticked and issue archived)
