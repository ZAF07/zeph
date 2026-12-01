# 01 — A Learning Aim held across a Conversation

Status: ready-for-agent
Track: A
Blocked by: none

## Parent

`.scratch/zeph-more-intentional/PRD.md` (user stories 1–23, 27, 29, 47–53). Decisions: `.scratch/zeph-more-intentional/grill-decisions.md` (3–5, 7, 10, 11, 14, 18). ADR-0037. Term: **Learning Aim** in `CONTEXT.md`.

## What to build

Zeph holds what it is trying to understand about the User across the replies of a Conversation, instead of deciding fresh each reply.

- **The Reply Plan form gains `learning_aim`**, with this shape (agreed in the grill):

  ```json
  "learning_aim": {
    "aim": "understand their money situation: savings, how long they can last",
    "from": "conversation" | "curiosity" | "thread" | "engaging",
    "curiosity": 3,
    "thread": null,
    "status": "learning" | "learned" | "set_aside",
    "learned_so_far": ["about 3 months of savings", "mum may help"],
    "still_missing": ["any debts or fixed costs", "whether they'd take any job"],
    "changed_because": null | "brushed_off" | "<free text>"
  }
  ```

  Read like other form fields: a missing or odd value reads as no aim and never makes the form unreadable. `curiosity` and `thread` are numbers from the lists shown (as in `bring_up`); at most one is set; code drops a number not in its list. `"brushed_off"` is a fixed value later code reads.
- **Saved** in the Reply Plan's stored form (jsonb). No new table or column; the repository reads and writes the key; older plans have none.
- **Carried across replies:** the line each Reply Plan is shown for an earlier Reply Plan of this Conversation adds the aim, its status, what was learned and what is missing.
- **`reply_plan_prompt` rewrite** (seed), the whole prompt side of this PRD in one go so no other issue touches this prompt:
  - principle 1 keeps its spirit and adds that Zeph holds a Learning Aim under every conversation, which needn't show in every reply;
  - a new principle "Hold a learning aim lightly": chat naturally, task questions included; give room; ask toward the aim only at an opening, in Zeph's own words, building on what they just said; change it when the moment changes; never announce or chase it;
  - a `learning_aim` section: what each part means; pick order (what their message opens up → the previous aim picked back up → a due Curiosity → an open Life Thread due for news → engaging); weighing (relevance first; earlier in the list matters more; one on its last day deserves an opening today if any comes); before picking a due Curiosity, check Recent Messages and, if already answered, set it as the aim with status learned instead of asking; when the User comes back to the previous aim's topic it comes before due Curiosities; struggling allows only listening questions toward an aim about what they're going through; a brushed-off aim is set aside with `"brushed_off"`; each Need's Curiosity rule still holds;
  - `guidance` says what to ask toward only when this reply takes an opening, never "optionally", never Zeph's guess;
  - tightened reasons to skip a due Curiosity: "sensitive" means the topic itself is painful, not a tired evening; "leaving" means they said they're going; a topic winding down is a good moment to ask;
  - final check adds "did I keep my learning aim in mind and take an opening if there was one?";
  - output shape and type list add the field.
  The 1 Dec draft (`reply_plan_prompt.new.txt` in that session's scratchpad) is out of date; write from the decisions. Some lines refer to things later issues show (last day to ask: 02; previous Conversation's aim: 03); that's expected.
- **Migration** reloads `reply_plan_prompt` with `reload_prompt_unless_edited`. **`docs/PROMPT_EDITS_AND_DEPLOYS_GUIDE.md`** gets the hand-merge steps for the owner's edited prod prompt (prod was last hand-merged 1 Dec 2026, 10:59 UTC).
- Update `docs/message-pipeline/README.md` for the Reply Plan's new field.

## Acceptance criteria

- [ ] A Reply Plan's `learning_aim` is saved with it, and the next Reply Plan of the same Conversation is shown it (aim, status, learned, missing)
- [ ] An odd `learning_aim`, or a `curiosity` / `thread` number not in the lists shown, is dropped without failing the reply
- [ ] The seeded `reply_plan_prompt` holds the new principle, the `learning_aim` section with every rule above, the tightened skip reasons, the final-check line and the field in the output shape
- [ ] The migration reloads the prompt where no Admin edited it and keeps an edited one
- [ ] The deploy guide has the hand-merge steps for this prompt
- [ ] Checked in the running app (`/run`): a few messages in one Conversation; the Model Call Log shows each Reply Plan answering with a `learning_aim`, and the next one seeing it
- [ ] pytest, ruff, ruff format and mypy pass

## Blocked by

None - can start immediately.
