# Copy of prod's Reply Plan prompt (25 Nov 2026)

The next deploy runs migrations 0080 to 0101. They drop the stored `reply_plan_prompt`, so the Admin's edited text on prod is replaced by the seed's. See issue 28 in `../issues/archive/`.

- `reply_plan_prompt.prod-2026-11-25.txt`: the edited prompt as stored on prod (25,895 characters, last saved 23 Nov; checked against prod's hash).
- `reply_plan_prompt.seed-at-9d1af553.txt`: the seed text of the release prod runs, to see what the edit changed.
- `reply_plan_prompt.merged-2026-11-26.txt`: the edit with the release's new rules added (26 Nov 2026), ready to paste after the deploy. Updated 1 Dec 2026 with migration 0114's new Curiosity part (Zeph digs deeper issue 01).

If the prompt is edited on prod again before the deploy, take a new copy first.

## To restore after the deploy

The full guide, for this and later deploys, is `docs/PROMPT_EDITS_AND_DEPLOYS_GUIDE.md`.

1. Deploy as usual. The Reply Plan prompt on prod is now the new seed text, which has the new Curiosity and Pattern sharing rules.
2. See what your edit changed: compare the two files here.
3. Dashboard → Admin → Prompts & models → Reply Plan → Prompt. Put your changes back into the new text. Don't paste the old prompt over it whole, or the new rules are lost.
4. Save. It applies from the next reply.
5. Send Zeph a message and check the reply reads right.

The other edited prompts (`persona`, `persona_outlook`, `response_prompt`, `understanding_prompt`) are not touched by this deploy.

## 1 Dec 2026

Prod is at 0112. Its Reply Plan prompt is the merged file as pasted on 27 Nov (`reply_plan_prompt.prod-2026-12-01.txt`). The merged file now also has 0114's and 0115's changes: paste it after the next deploy. `curiosity_keeping_prompt.prod-2026-12-01.txt` is the plain seed text, so it reloads by itself. See "Open now" in `docs/PROMPT_EDITS_AND_DEPLOYS_GUIDE.md`.

The merged file also has 0118's changes (Zeph digs deeper issue 02: following up, the four reactions and `follow_up_curiosity`).

0119 (Zeph digs deeper issue 03) changes `curiosity_keeping_prompt` and `pattern_tagging_prompt`, not `reply_plan_prompt`. Both are unedited on prod as far as we know, so they reload by themselves.

## 1 Dec 2026, later: learning aim (0121)

`reply_plan_prompt.merged-2026-12-01.txt` is the new seed text from migration 0121: your merged prod prompt with the learning aim added (Zeph more intentional issue 01). Paste it after the 0121 deploy if you haven't edited the Reply Plan prompt since 1 Dec 2026, 10:59 UTC. See "0121" in `docs/PROMPT_EDITS_AND_DEPLOYS_GUIDE.md`.
