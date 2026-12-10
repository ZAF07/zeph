# 20 — Research: a possible reason built mostly on chats with Zeph got shared

Status: ready-for-agent
Track: B
Type: research
Blocked by: —

Read `docs/pattern-pipeline/README.md` first. Owner's prod data, read-only with `ssh zeph-deploy` (never write to prod).

## Question

Why was the possible reason on Journey `c63d62c5-de50-4a1b-86bc-c66c056a1cbe` (Formulation `3e97dec2-4cf5-45d0-97d4-1bc5540af4fe`, owner's User) ready to share, when most of its evidence is the User reacting to Zeph itself? And what should stop that?

## What we know

- The Formulation's reasoning cites "asshole", "what the fuck is wrong with you", "you brushing me off?", all said to Zeph about Zeph's short replies. Its own `missing_evidence` asks "whether the same sharp reaction appears with friends, their girlfriend, their mum… or whether it is mostly about Zeph."
- Explore was reached at 17:34:26 on 10 Dec, the same moment Share was planned, with no exploring in that Conversation. Explore is code's "ready to share" rule (`exit_criteria_explore`): at least 2 supporting Observations, none against newer, entry published, sharing limits.
- When shared, Zeph said "my own replies have been short at times… that'd annoy anyone", which muddled the theory.
- In the chat the User's life didn't show the sharp anger at all (issue 17).

## What to find

1. List the Formulation's supporting and against Observations (`formulation_evidence`, `observations`): their quotes, and whether each is about Zeph or about the User's life.
2. Is there anything today that tells an Observation about Zeph from one about their life? Where are Observations made (`core/observations.py`), and does the prompt allow reactions to Zeph as evidence?
3. Propose the smallest fix, with trade-offs. For example: Observations about how they react to Zeph don't count toward "ready to share"; or at least one supporting Observation must be from their life outside Zeph; or the Observation prompt stops making them. Note how many current prod Formulations (all Users, counts only) the rule would hold back.

## Output

Write the answer under `## Answer` in this file. If a fix is clear, draft it as a new issue file (next free number, `Status: needs-triage`) and link it. No code changes in this issue.

## Acceptance criteria

- [ ] The evidence list, each marked about Zeph or about their life
- [ ] Where Observations about Zeph come from, with file and prompt references
- [ ] A proposed fix with trade-offs and prod counts, drafted as a `needs-triage` issue if clear
- [ ] Only read-only queries run on prod

## Answer

## Comments
