# 04 — Explaining replies need a knowledge item

Status: ready-for-agent
Type: feature
Track: B
Blocked by: —
Grill: Q5
PRD stories: 23, 25–31
Closes: knowledge-led-replies issue 08

## Parent

`.scratch/journey-manager/PRD.md`

## What to build

Code only. Prompt lines for this land in 05 (Track A owns the planner prompt).

- **Moves get an "explains" flag** (Admin-editable, like "asks a question"). Migration sets it on Reframe, Offer a perspective and Push; 05 adds the new Moves with it.
- **The rule, on Understand Stage Plans:** a plan whose lead or supporting Move explains, and that chose no knowledge item (or one it wasn't shown), is refused and asked once more, told why.
- **Still none:** code writes a gap note (`gap_notes`, the existing shape) and calls the existing web search port (Tavily) once with the plan's topic, within the User's daily web search limit. A usable result is given to the planner for that reply only, as a source to think with; its URL is kept on the Stage Plan. The reply never says it searched.
- **Still nothing usable** (no result, limit used up, Web Search off): the plan falls back to its Ask or an acknowledgement with no explanation (no explaining Move).
- Log each outcome on the Stage Plan (`knowledge_rule`: ok / retried / web / fallback) so 07 can count it.

## Acceptance criteria

- [ ] An explaining plan with no item is asked again; the second plan with an item is used (World test)
- [ ] Still none: a gap note is written and web search is called; the result reaches the planner and the URL is kept (World test)
- [ ] Limit used up or no result: no explaining Move in the reply, gap note still written (World test)
- [ ] A plan with an asking Move and no item passes (World test)
- [ ] Migration sets the flag; an Admin's edited Move is kept
- [ ] `/run`: a message on a topic with no item ends in web or fallback, shown in the Model Call Log and the Stage Plan
