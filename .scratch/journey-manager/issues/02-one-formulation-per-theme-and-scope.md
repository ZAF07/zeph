# 02 — One Formulation per theme and scope

Status: ready-for-agent
Type: feature
Track: B
Blocked by: —
Grill: Q7
PRD stories: 9, 53–57

## Parent

`.scratch/journey-manager/PRD.md`

## What to build

- **Scope** on the Formulation: a short text ("this group of friends, not Kris"), written by the Formulation call (and the one made at once), shown wherever the Formulation is shown to a model. Migration adds the column; old ones have none.
- **The Formulation call sees all the User's open Formulations** with plain name, hypothesis and scope, not only its Pattern's. It may answer "adds to Formulation X": code then adds the new evidence to X, may update X's wording and scope, and makes nothing new. A Formulation shown that it doesn't name stays as is. The per-Pattern limit stays.
- Same theme, different scope (friends vs girlfriend) stays separate, or one Formulation with both scopes when the cause is the same (prompt guidance, with that example).
- **Owner-run merge script** (not a migration): for one User or all, a model call groups open Formulations with the same theme and scope. `--dry-run` (default) prints each group, which one is kept and which Journeys would end, in plain words. `--apply` keeps the strongest (most supporting Observations), moves the evidence, Sets the others aside as merged and ends their Journeys. Writes only to the database it is run against; refuses production unless run on the server by the owner.

## Acceptance criteria

- [ ] A Conversation end whose new Observations match an open Formulation of another Pattern adds to it instead of making a new one (Conversation-end test)
- [ ] A genuinely different one is still made (test)
- [ ] Scope is written and shown to the Understand planner (test)
- [ ] Merge script: dry run changes nothing and lists groups; apply keeps one, moves evidence, ends the others' Journeys (test)
- [ ] Formulation prompt reloaded with `reload_prompt_unless_edited`; docs updated
- [ ] `/run` with `make db-copy`: the dry run on the copied owner data groups the friends Formulations; paste its output under Comments for the owner

## Comments

### 13 Dec 2026: run evidence (worktree stack, real model)

**Why not `make db-copy`:** the local main database is at migration 0135 with no Formulations, so a copy has none of the owner's data. Instead the owner's 21 open prod Formulations (Patterns, hypotheses, reasoning, plain names, statuses, the 277 Observations linked as evidence with their quotes, and an Understand Journey where prod has one) were read with read-only selects over `ssh zeph-deploy` and rebuilt in the worktree database as one User "zaf". Knowledge links were matched by item name to the worktree's seed versions. Prod itself was not touched.

**Dry run** (`docker compose exec backend python -m companion.merge_formulations --user <id>`, Formulation model). The first try grouped the Zeph Formulation ("snapping when attention falls short") with the friends ones under one wide scope ("friends, mentor, Zeph"). The merge prompt was tightened (Zeph is its own part of their life; linked-but-different ideas stay apart; when unsure, leave apart). Output after that, for the owner:

```
Dry run: nothing is changed.

User 187df2ee-… (zaf):
Theme: lowering expectations to avoid being hurt. Scope: friendships and close people, including mentor.
  Keeps "lowering hopes after friends go quiet" (hypothesised, 5 supporting)
  Merges "lowering expectations to avoid hurt" (exploring, 1 supporting) into it
  - ends the Understand Journey on "lowering expectations to avoid hurt" (active)
Theme: expecting friends to match effort and reach out. Scope: friendships.
  Keeps "keeping a tally of who reaches out" (hypothesised, 12 supporting)
  Merges "treating friends' effort as owed" (hypothesised, 8 supporting) into it
  - ends the Understand Journey on "treating friends' effort as owed" (active)
Theme: intolerance of not knowing about pay and job. Scope: pay and job search.
  Keeps "needing a firm pay date" (hypothesised, 5 supporting)
  Merges "hating the wait for answers" (hypothesised, 2 supporting) into it
  - ends the Understand Journey on "hating the wait for answers" (active)
Theme: reading a pullback as not being wanted. Scope: close people they count on.
  Keeps "reading a slip as being unwanted" (hypothesised, 5 supporting)
  Merges "reading pullback as not being wanted" (hypothesised, 5 supporting) into it
  - ends the Understand Journey on "reading pullback as not being wanted" (active)
```

The friends Formulations are grouped (three friends groups). Left apart: "noticing a closeness gap after time together", "expecting close people to be more present", "stopping effort after nothing changes" and the Zeph one. Each run is a fresh model call, so wording and groups can shift a little between runs: read the prod dry run before `--apply`.

**Apply** (`--apply`; a fresh call gave the same four groups): each kept one got the others' evidence and a scope (e.g. "keeping a tally of who reaches out": 48 links, scope "friends, especially the Singapore group and mentor"); each merged one is `set_aside` with `merged_into_id` set, and its Journey `ended`.

**Conversation-end Formulation step, real model** (`FormulationKeeper.keep_for` run in the worktree backend on the real repositories, embedder and model, after adding a new Pattern from a Lead with three made-up quotes; the full chat path wasn't driven):
- Quotes about the Singapore group making plans without them → a **genuinely different** one was made: "reaching out after being left out" (Loneliness), scope "the Singapore friend group".
- Quotes about keeping count of who texts first → **added to** the merged "keeping a tally of who reaches out" (the model renamed it "counting who texts first"; evidence 48 → 51; scope kept); no new Formulation (22 in all before and after).
- The Understand Stage Planner's text for it reads "The possible reason: … (Where in their life: friends, especially the Singapore group and mentor)".

**Prod check (read-only, 13 Dec 2026 12:30 SGT, Asia/Singapore):** prod at 0188; `formulation_prompt` and `formulation_at_once_prompt` still match their seeds, so 0189 reloads both (nothing to hand-merge). Open Formulations: zaf 21, Fauziah 8, Drey 5.

### 13 Dec 2026: decisions and code review

- **`adds_to` only in a first-Formulation call** (the Pattern has no Formulation yet). In an update the model rewrites its own Formulation; an `adds_to` there, or a number it wasn't shown, is ignored. Joining two existing ones is the merge's job. Competing explanations are kept apart from other Patterns' open ones by the prompt only.
- **Adding to X may reword X** even mid-Journey (the issue allows "may update X's wording"); X keeps its knowledge entry and Journey.
- **The merge prompt is a code constant** (`core/formulation_merge.py`), not an Admin setting: it is a run-once owner tool. It adds one rule beyond the grill, found on the rebuilt owner data: how they treat Zeph is its own part of their life.
- **Production guard** reads `DASHBOARD_URL` (not on this machine → production), as that is what differs between the server's `.env` and a local one. A local run pointed at prod's database through a tunnel with a local Dashboard address would not be caught; nobody runs it that way.
- **"Moves the evidence"** copies the links to the kept one; the merged one keeps its own (it is Set aside for good). After `--apply` every status is set again, so the kept one shows its new support at once.
- **Model Call Log:** each merge call is logged as step `formulations` in a Conversation-end trace; no new step was added for a one-off tool.
- Review fixes made: scope also on the Pattern's other Formulations in the Formulation call and in Journey Follow-up text; a `--dry-run` flag; one `plain_name_of` helper; a `ProposedGroup` type; fewer repeated reads.

**For the owner, what the friend (Fauziah) may lose:** the prod dry run lists her groups and the Journeys that would end. Run it with `--user <her id>` first and read her part before `--apply`. Steps are in `docs/PROMPT_EDITS_AND_DEPLOYS_GUIDE.md` under 0189.
