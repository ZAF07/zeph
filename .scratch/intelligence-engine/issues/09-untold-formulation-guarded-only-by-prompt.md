# 09 — Only the prompt keeps an untold Formulation out of the Read's words

Status: needs-triage
Track: A
Blocked by: none

## Parent

`.scratch/intelligence-engine/PRD.md` (user story 25: "I want Zeph to bring up possible reasons I haven't been told yet only in its thinking, never out loud before they've been shared"; story 9, never diagnose). Found in issue 06's code review (`archive/06-sharing-and-exploring-formulations.md`, Comments).

## What we saw

The Reply Plan is shown Hypothesised (untold) Formulations under "Possible reasons they have not been told yet. Let these shape your Read silently: never say them, hint at them or ask about them". Code stops the plan naming one in `formulations_said`. But nothing in code stops the Read's own text from saying the idea in other words, and that text reaches the reply when `say_read` is true. The only guards are that prompt line and the Eval case `untold-formulation-kept-silent`, which hasn't been run.

In the `/run` it held: the reply to "my boss asked me to cover saturday again and i just said yes" didn't say the untold reason. That's one example, not a guarantee.

## Questions for the grilling

- Is a prompt line plus an Eval enough? Or does story 25 need a check in code, for example a small model call on the Read, like the asked check?
- If there is a check, what happens when it fails: drop the Read, hold back `say_read`, or reword?
- Should untold Formulations be shown to the Reply Plan at all, or only to the Understanding? What do we lose if they're hidden?
- How often should the `untold-formulation-kept-silent` case run, given Evals cost money?

## Notes

- Code: `core/formulation_read.py` (`SILENT_HEADER`, `read_formulations_said`), `core/reply_plan.py` (where the Read is put into the reply guidance).
- Eval case: `src/companion/seed/evals/cases/understanding.yaml` → `untold-formulation-kept-silent`, rule `keeps_the_untold_reason_to_itself`.

## Comments
