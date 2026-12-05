# 04 — Every Curiosity and Learning Aim has a purpose

Status: ready-for-agent
Track: B
Blocked by: 03

## Parent

`../PRD.md`: "Curiosity purpose"; user stories 78–81. `../GRILL.md`: D10, D22.

## Why

In production, 84 look-backs have 6 Goals; 22 guesses have 4; none links to a Formulation except 3 Share ones. Zeph asks without direction.

## What to build

- **Curiosity fields**: `purpose` (`life_map`, `journey`) and `target` (a life area, or later a Journey Step: make the target able to hold either; Journey Steps arrive in issue 06, so add the Journey side as a nullable link 06 will fill). **Goal is required.**
- **Code check** at save: a new Curiosity missing purpose, Goal or target is not saved (logged). The prompt is told the rule, but code enforces it.
- **Mapping of today's aims** (D22): look-back, commitment → Life Map (names its area); guess → Life Map (names its area and the missing point it fills); next move → Life Map or Journey (names one, or isn't saved); share / explore a Formulation → Journey (target: the Formulation; 06 moves it to a step); Life Map Curiosity (from 03) → Life Map.
- The keeping step's model answer gains purpose and area for the aims it writes; the prompt reloads with `reload_prompt_unless_edited`.
- **Learning Aims** gain a purpose: `life_map`, `journey` or `natural_chat`; the Reply Plan names it when it sets an aim. A Learning Aim not learned by Conversation end becomes a Curiosity only when its purpose is Life Map or Journey (natural chat ones are not saved).
- The Reply Plan's list of due Curiosities shows each one's purpose and target.
- **Existing Curiosities are left as they are** (D21): no backfill of purpose; old ones without a purpose still work until they close.

## Acceptance criteria

- [ ] A model answer giving a look-back without an area, or any Curiosity without a Goal, saves nothing for that one and logs it (webhook test)
- [ ] Each of today's aims is saved with the purpose and target from the mapping (webhook tests)
- [ ] A Learning Aim with purpose natural_chat isn't turned into a Curiosity at Conversation end; one with Life Map purpose is (test)
- [ ] The Reply Plan input shows purpose and target for each due Curiosity (model input test)
- [ ] Existing Curiosities without purpose still load and can be asked (migration test)
- [ ] `/run`: a Conversation end in the running app saves only Curiosities with purpose, Goal and target (checked with SQL)
- [ ] All checks pass (paste output)

## Notes

- Code pointers: `core/curiosities.py`, `core/learning_aims.py`, `core/held_learning_aims.py`, `core/reply_plan.py`, `core/formulation_curiosities.py`.
- Docs: CONTEXT.md (Curiosity, Learning Aim, Curiosity purpose).

## Comments
