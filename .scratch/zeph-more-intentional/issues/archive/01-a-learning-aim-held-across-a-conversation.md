# 01 — A Learning Aim held across a Conversation

Status: completed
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

- [x] A Reply Plan's `learning_aim` is saved with it, and the next Reply Plan of the same Conversation is shown it (aim, status, learned, missing)
- [x] An odd `learning_aim`, or a `curiosity` / `thread` number not in the lists shown, is dropped without failing the reply
- [x] The seeded `reply_plan_prompt` holds the new principle, the `learning_aim` section with every rule above, the tightened skip reasons, the final-check line and the field in the output shape
- [x] The migration reloads the prompt where no Admin edited it and keeps an edited one
- [x] The deploy guide has the hand-merge steps for this prompt
- [x] Checked in the running app (`/run`): a few messages in one Conversation; the Model Call Log shows each Reply Plan answering with a `learning_aim`, and the next one seeing it
- [x] pytest, ruff, ruff format and mypy pass

## Blocked by

None - can start immediately.

## Comments

### 1 Dec 2026: what was built

- **The seed is now the owner's prod prompt.** The issue's "principle 1", "principle 9" and "final check" only exist in the owner's edited prod prompt; the old seed was the short text with none of them. The owner chose (this session) to build the new seed on `.scratch/pattern-pipeline/prod-prompt-copies/reply_plan_prompt.merged-2026-11-26.txt` plus the learning aim parts. Seed and prod now say the same thing. Five older tests that checked the short seed's exact words were updated to the prod words, each still checking the same rule (Read conditions, directness levels, skip reasons, Check-in when the reply asks, Knowledge by number).
- **Code.** `LearningAim` (`core/models.py`) on `ReplyPlanForm`. `core/learning_aims.py` reads it: no aim text, an unknown `from` or status, or a non-object reads as no aim; a Curiosity number is kept only for `from: curiosity` and a Thread number only for `from: thread`, each only when in the list shown (so at most one); `changed_because` written as "brushed off", "Brushed_Off" or "brushed-off" is saved as the fixed `brushed_off` (added after review, since issues 04 and 05 read it). It is saved in `reply_plans.form` as `learning_aim` with `source` (the form's `from`) and the Curiosity's question or Thread's title beside its ID; older forms read as none. `format_earlier_reply_plan` adds "Learning aim (status[, why], from …): aim. Learned so far: …. Still missing: …."
- **Prompt, migration, docs.** Migration **0122** (renumbered after issue 02 took 0121) reloads `reply_plan_prompt` with `reload_prompt_unless_edited`. `docs/PROMPT_EDITS_AND_DEPLOYS_GUIDE.md` has a 0122 section: if prod is unchanged since 1 Dec 10:59 UTC, paste `.scratch/pattern-pipeline/prod-prompt-copies/reply_plan_prompt.merged-2026-12-01.txt` (equal to the new seed); otherwise nine hand-merge steps. `docs/message-pipeline/README.md` has the new bullet and the Reply Plan input row.
- **Review** (`/code-review`): Standards, no hard violations; taken: a clearer name in the reader. Left: sharing `read_number` across modules, a small type for the Curiosity/Thread pair (judgement calls). Spec, nothing missing and no scope creep; taken: normalising `brushed_off`. Noted: "each Need's Curiosity rule still holds" is in the prompt only; code doesn't drop a Curiosity aim under a Need that never asks.

### Evidence

- **Tests:** `tests/test_learning_aim.py` (saved and shown to the next plan; set-aside keeps why; six odd aims read as none and the reply still goes out; odd lists; Curiosity and Thread numbers kept only from their list and only for their `from`; an older plan without the key still reads; brush-off written three ways saved as `brushed_off`). `tests/test_learning_aim_prompt.py` (migration reloads unedited, keeps edited; 34 rules in the seed prompt).
- **Checks on the final rebased code:** `uv run pytest` 2915 passed; `ruff check`, `ruff format --check`, `mypy src` clean.
- **Running app (`/run`).** Worktree stack on a `make db-copy` copy of real data, real models, the logging chat channel (nothing reached Telegram), the owner's Admin account linked to a fake chat.
  - Migration: on the copy, 0122 loaded the new seed (the local prompt was unedited). Then, with the version set back and the prompt set to "Owner edited Reply Plan prompt.", a restart kept it and logged "Kept the stored reply_plan_prompt: it differs from the previous seed…". After the rebase, a fresh copy migrated 0120 → 0121 → 0122 and loaded the new prompt.
  - One Conversation, four messages (salary cut by 30%; "maybe 3 months of savings"; "mum said she might help"; "anyway enough of that. what should i cook tonight"). The Model Call Log shows each Reply Plan answering with `learning_aim`: from conversation, learning, learned 1 → 2 → 3, missing 3; then on "enough of that" a new aim from engaging with `changed_because: brushed_off` (the money notes kept in `learned_so_far`). The 4th Reply Plan's logged input shows the three earlier aims, e.g. "Learning aim (learning, from the conversation): understand their money situation: how far three months of savings actually stretches. Learned so far: Salary is being cut by 30% from next month; They have maybe three months of savings. Still missing: …". The 2nd reply asked toward the aim at an opening ("Is it just your money in that picture, or does your girlfriend's income count too?"); the 4th answered the cooking question and left the money alone.
  - On the rebased build, two messages (root canal quoted 1800; "insurance covers maybe half"): both plans in one Conversation, aim from conversation, learned 1 → 2, and the second plan's input holds the first's "Learning aim (" line.
- **Seen, not in scope:** on the 4th message the model set `changed_because: brushed_off` on the new engaging aim rather than writing a set-aside entry for the old one; issue 04 (keeping at Conversation end) should read it that way or the prompt may need a line. One reply began with a "[1 Dec 2026 23:15]" time stamp, a reply-format quirk from before this change.
- **Eval cases** for the learning aim are issue 06's (drafted later; evals cost money, the owner runs them).

## Deploy notes

What you need to do at deploy: prod's Reply Plan prompt is edited, so 0122 will keep it. If you haven't changed it since 1 Dec 10:59 UTC, paste `.scratch/pattern-pipeline/prod-prompt-copies/reply_plan_prompt.merged-2026-12-01.txt` on the Dashboard. Otherwise the guide lists nine hand-merge steps (`docs/PROMPT_EDITS_AND_DEPLOYS_GUIDE.md`, section "0122: Zeph holds a learning aim").

## Completion

- Completed: 2026-12-01
- Commits: `beb511c8` "Zeph more intentional issue 01: a Learning Aim held across a Conversation", `510edf52` "Learning aim: save a brush-off as the fixed brushed_off value; update knowledge prompt test to the prod wording", `850b9275` "Learning aim: renumber migration to 0122 after issue 02's 0121", `aedfde54` "Intentional issue 01 done: archive the issue with evidence; CONTEXT and ADR-0037 say what is built"; merged to main in `37d4816d` "Merge branch 'intentional-01-learning-aim': a Learning Aim held across a Conversation (intentional issue 01)"
- Checks on the final code: `uv run pytest` 2915 passed; `ruff check`, `ruff format --check` and `mypy src` clean.

## When you deploy (owner, added 2 Dec 2026)

Prod was on migration 0120 on 2 Dec 2026, so the next deploy runs 0121 to 0127 together. Migration 0122 changes `reply_plan_prompt`. Prod's is your edit, so it is kept: after the deploy, paste the whole of `.scratch/pattern-pipeline/prod-prompt-copies/reply_plan_prompt.merged-2026-12-01.txt` on Admin → Prompts & models → Reply Plan (your prod prompt still matched the 26 Nov merged copy on 2 Dec). The full list, with the two pastes you must do (Reply Plan prompt and Persona), is in issue 06's "When you deploy" section (`.scratch/zeph-more-intentional/issues/archive/06-voice-examples-and-learning-aim-eval-cases.md`) and `docs/PROMPT_EDITS_AND_DEPLOYS_GUIDE.md`.
