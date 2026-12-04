# 10 — A Formulation said only in the Read may never get its reaction judged

Status: needs-triage
Track: A
Blocked by: none

## Parent

`.scratch/intelligence-engine/PRD.md` ("Reactions to a Formulation, judged at Conversation end for each Formulation brought up (through a Curiosity, a Check-in or the Read)"; stories 18–21). Found in issue 06's `/run` (`archive/06-sharing-and-exploring-formulations.md`, Comments).

## What we saw

At Conversation end, the keeping call judges a reaction only for the Formulations it is told were brought up: those a raised Curiosity or a Check-in carried, and those a said Read named in `formulations_said`. In the `/run`, "why do I do that though?" got a said Read that clearly drew on the shared Formulation, and People-pleasing was chosen as knowledge. But the Reply Plan left `formulations_said` empty. If the User had answered "that's not me" there, the rejection would not have been recorded, and the Formulation could be brought up again.

Reactions to Curiosities and Check-ins are always tracked; only Read-only mentions are at risk.

## Questions for the grilling

- Should a said Read count as bringing up every sayable Formulation, or the ones whose pinned knowledge entry was chosen, instead of trusting `formulations_said`?
- Or should the keeping call be shown all sayable Formulations and decide itself whether each came up?
- Does missing a reaction matter less for "recognised" or "unsure" than for "rejected" (story 18: drop it for good)?
- How do we measure it: an Understanding Eval check that `formulations_said` is filled when the Read draws on one?

## Notes

- Code: `core/formulation_read.py` (`read_formulations_said`), `core/formulation_curiosities.py` (`formulations_brought_up`), `core/curiosities.py` (`CuriosityKeeper.keep_from`).
- The Eval check `formulation_said` exists (case `told-formulation-said-when-asked-why`) but hasn't been run.

## Comments
