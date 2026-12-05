# 05 — Tiers, knowledge gating by Tier, Plan pages, Pricing Copy

Status: ready-for-agent
Track: A
Blocked by: 01

## Parent

`../PRD.md`: "Tier", "Everyday reply knowledge", "Copy and migrations"; user stories 1–11, 85–87. `../GRILL.md`: D1, D7, D19, D26.

## What to build

- **Tier** per User: `understand`, `reflect`, `act` (ordered; each includes the ones below). An everyone-default (Understand) and a per-User override, set by Admins, working like Feature switches (setting a User back to match everyone drops their own). Not a Feature.
- **One core question**, used everywhere later: does this User's Tier include a stage.
- **Knowledge gating, in one function**: builds the knowledge text for a prompt from an entry, the User's Tier and what the step needs. Base fields (definition, explanation, mechanism, limitations, claims, sources) for every Tier; `origins`, `reflection_questions`, `misreadings` from Reflect; `steps`, `dose`, `signs_its_working`, `obstacles` only for Act; **`not_when` always**. Everyday replies use it (all types, every Tier). It is the only place fields are gated.
- **Admin**: the Admin **Plans** page (today a "to build" placeholder) shows the three Tiers and sets the everyone-default; the Admin **Users** page sets one User's Tier. Admin API endpoints for both.
- **User**: the **Plan** page (today a placeholder) and the Home Plan card show the User's Tier and what it includes, from Copy.
- **Pricing Copy**: plans renamed and lines rewritten exactly as in GRILL D26 (Free/Plus/Pro → Understand/Reflect/Act); prices stay. Reloaded only where no Admin edited it. Check Landing and How it works still read well.
- **Downgrade**: nothing is deleted; a later issue's steps above the Tier pause (06 reads the Tier).
- No upsell in chat: nothing in this issue adds selling lines to any prompt.

## Acceptance criteria

- [ ] Admin sets the default and one User's Tier; setting the User back to the default drops their own (API tests + `run-dashboard`)
- [ ] For a practice entry, an Understand User's reply input has the base fields and `not_when` but no `steps` or `dose`; an Act User's has them all; a Reflect User gets `origins`/`reflection_questions`/`misreadings` but not Act fields (webhook tests on model input)
- [ ] Plan page and Home Plan card show the Tier (Vitest + `run-dashboard` 1280/390; pixel test passes)
- [ ] Pricing shows Understand / Reflect / Act with the agreed lines; an Admin-edited slot is kept (migration test + browser)
- [ ] `/run`: switch a User Understand → Act on the Admin page, ask about a practice in chat, and the Model Call Log shows the gated fields change
- [ ] All checks pass (paste output)

## Notes

- Code pointers: Feature switch code (`features` admin page and its backend) as the pattern; `core/knowledge_retrieval.py` (`format_knowledge_entry`); web `app/(dashboard)/admin/plans`, `admin/users`, `(user)/plan`; `seed/copy.yaml` (Pricing slots).
- Docs: CONTEXT.md (Tier: built), ADR-0042 status.

## Comments
