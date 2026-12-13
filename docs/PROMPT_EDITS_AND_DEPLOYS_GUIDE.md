# Keeping your prompt edits across a deploy

For the Admin who edits prompts on the Dashboard and deploys releases.

## The problem in one minute

- A prompt has two homes: the **seed** in the code (`src/companion/seed/platform_settings.yaml`) and the **stored** text on prod, which is what Zeph uses.
- When you edit a prompt on the Dashboard, only the stored text changes.
- When a release changes a seed prompt, a migration decides what happens to the stored text on deploy:
  - **You never edited it:** the new seed text loads. Nothing to do.
  - **You edited it:** your text is kept, the new seed text does **not** load, and the backend log says so. You merge the new text in by hand.
  - **Old migrations (0101 and earlier) are the exception:** they wipe your edit and load the new seed text, with no warning. Take a copy first.
  - **One deploy runs both kinds on the same prompt:** the old ones run first and wipe it, so the newer ones find nothing to keep and log nothing. The new seed text loads whole. Treat it as wiped.

So after a release that changes a prompt you edited, one side is always missing: either the release's new rules, or your edit. The steps below put them back together.

All commands run from the project folder on your own machine.

## Before a deploy

**1. See which prompts you have edited.** Dashboard → Admin → Prompts & models (and Persona). An edited one says "Last saved … by …". An untouched one says "Using the starting values".

**2. See which prompts the release changes.**

```
git fetch origin
git diff origin/production main -- src/companion/seed/platform_settings.yaml
```

If no prompt you edited shows up, deploy and stop here.

**3. Take a copy of each edited prompt the release changes.** Put the setting's key (the name in the seed file, such as `casual_planner_prompt`) in both places:

```
ssh zeph-deploy 'cd ~/zeph && docker compose exec -T postgres sh -c "psql -U \$POSTGRES_USER -d \$POSTGRES_DB -At -c \"select value #>> '\''{}'\'' from platform_settings where key = '\''casual_planner_prompt'\''\""' > .scratch/pattern-pipeline/prod-prompt-copies/casual_planner_prompt.prod-$(date +%F).txt
```

This only reads. Open the file and check it is your prompt.

Copies live in `.scratch/pattern-pipeline/prod-prompt-copies/`. Take a new one if you edit the prompt again before deploying.

## Deploy

Deploy as usual (`docs/DEPLOYMENT_GUIDE.md`).

## After the deploy

**4. Check which side is missing.** Look for the warning:

```
ssh zeph-deploy 'cd ~/zeph && docker compose logs backend 2>&1 | grep "Kept the stored"'
```

| What you see | What is on prod now | What to merge in |
| --- | --- | --- |
| A line naming the prompt | Your edit | The release's changes |
| No line, and the Dashboard says "Using the starting values" | The new seed text | Your edit, from the copy |

**5. Find the text to merge in.**

- **The release's changes:** the diff from step 2 (run it before the deploy, or use the two commits in place of `origin/production` and `main` after).
- **Your edit:** compare your copy with the seed text it was made from. For a prompt key and the commit prod ran before the deploy:

  ```
  git show <old commit>:src/companion/seed/platform_settings.yaml > /tmp/old-seed.yaml
  ```

  Then compare that prompt in `/tmp/old-seed.yaml` with your copy in an editor (in VS Code: select both files → Compare Selected).

**6. Merge on the Dashboard.** Admin → Prompts & models → the service → Prompt.

- Start from what is on prod now and add the missing side to it.
- Never paste a whole old prompt over the new one: that drops the other side again.
- Save. It applies from the next reply.

**7. Check.** Send Zeph a message and read the reply. If the release added a behaviour (say, a new kind of question), check that too.

## Page text (Copy)

Text on Dashboard pages (Admin → Copy) follows the same rule, but with **no log line**: a release's new text loads only where you never edited that slot. An edited slot is kept silently.

- **Before a deploy:** see which slots the release changes.

  ```
  git diff origin/production main -- src/companion/seed/copy.yaml
  ```

- **After the deploy:** open each changed slot on Admin → Copy. If it still shows your edit, add the release's new words from the diff and save.

## If something went wrong

- **You deployed without a copy and the edit is gone.** The text is still in a nightly database backup from before the deploy (`docs/DEPLOYMENT_GUIDE.md`, Backups: kept 7 days on the server, 30 days in R2). Ask Claude to pull that one prompt out of the dump; don't restore the whole database.
- **You pasted over the wrong text.** Your copy and the seed file both still hold their side. Start again from step 6.

## Asking Claude to do it

Claude can do steps 1 to 5 and draft the merged prompt for you to read and paste. Say: "check my prompt edits before the deploy" or "merge my prompt edit after the deploy".

## What each release changed in the prompts

0113 to 0119 went to prod on 1 Dec 2026. The merged `casual_planner_prompt` (`.scratch/pattern-pipeline/prod-prompt-copies/casual_planner_prompt.merged-2026-11-26.txt`) was pasted the same day and checked against prod. The notes below say what each migration changed, for merging by hand later.

### 0114: Zeph asks its saved Curiosities (1 Dec 2026)

0114 changes the Curiosity part of `casual_planner_prompt` and adds an "ask by" date to `curiosity_keeping_prompt`. When you merge by hand, keep these from the new seed text:

- **Casual Planner prompt**, under `bring_up`, the Curiosity part:
  - "No more per reply than the list of them says, and none when the Conversation has none left" is gone. The Casual Planner is no longer told how many it may ask; code still caps it (Most Curiosities per reply).
  - New paragraph: "The Curiosities listed are things Zeph has been wondering about them. Zeph asks them the way a curious friend does …" through "… in the middle of a story it waits."
  - "ask by default" now lists the only four reasons to skip (upset; leaving; must answer something big; sensitive and the wrong moment) and says "The reply already asks a question" is not a reason. "Pick one, or more when the list allows more" became "Pick what fits the moment; don't stack them".
  - "test the water" no longer says "at most one … in a Conversation" (code already stops it after one).
  - `no_curiosity_why` asks for which of those reasons.
- **Curiosity keeping prompt**: a `not_after` ("ask by") day for each Curiosity when timing matters, in the text and in the JSON shape. Prod's copy is still the plain seed text, so it loads by itself.

`.scratch/pattern-pipeline/prod-prompt-copies/casual_planner_prompt.merged-2026-11-26.txt` already has these changes. Your line "Do not use Curiosities as excuses to redirect the Conversation or encourage disclosure" was replaced there on 1 Dec 2026, at your request, with: don't pull them away mid-story or press past what they want to share; a short answer once or twice isn't a no, so follow up gently; if they change the subject, circle back at an opening.

If prod has already passed 0112 when 0114 deploys, your edit is kept and the log says "Kept the stored casual_planner_prompt". Then add the changes above by hand (steps 5 to 7).

### 0115: noticed Patterns on the Agenda, asking naturally (1 Dec 2026)

0115 reloads `casual_planner_prompt` only if you never edited it. If you did, keep your edit and add these two changes by hand (step 6). If the deploy also runs the old migrations above, your edit was wiped and this text is already in; put your edit back around it instead.

1. In the opening list of what Zeph is given, change "(the Agenda: suspected Patterns," to "(the Agenda: Patterns Zeph has noticed or suspects,".
2. Right after the paragraph that starts "A Curiosity aimed at the Agenda was written by code to learn one thing" and ends "never offer a mood or state yourself.", add this paragraph, indented the same:

```
When you ask for another story, or about something the Agenda still
wants to learn about a moment (who was there, what was riding on it,
how they were doing going in), ask naturally, the way a curious friend
would: build on a specific moment they told you and mix in your own
thought ("Remember last week when your boss gave you those exact
instructions and you felt brushed aside? I wonder why that one got to
you…"). Never a run of direct questions one after another: that is an
interrogation. Never say "you tend to…", "you always…" or anything like
it about something Zeph has noticed or suspects but hasn't told them:
point to one moment instead.
```

`.scratch/pattern-pipeline/prod-prompt-copies/casual_planner_prompt.merged-2026-11-26.txt` already has both changes.

Three seeded Understanding Eval cases also reload unless you edited or archived them: `agenda-not-asked-after-brush-off`, `agenda-not-asked-after-asked-to-drop` and `agenda-not-asked-two-conversations-in-a-row`. If the log says "Kept the stored Eval Case" for one, change it on the Dashboard to match the seed file.

### 0117: free Agenda places aim at parts of life and unmatched Patterns (1 Dec 2026)

0117 reloads `pattern_keeping_prompt` only if you never edited it. If you did, keep your edit and add these changes by hand (step 6):

1. After the paragraph on the general description (it ends "Only its first letter is a capital."), add the paragraph that starts "Each unmatched Pattern also gets a situation:" through "Zeph would then ask about what they asked it to leave alone." from the seed file.
2. In the line before the JSON shape, change "no general description to write" to "no general description or situation to write".
3. In the JSON shape, add `"situation": "how they …",` after `"general": "one short sentence",` in both places, and change "<number of one that needs a general description>" to "<number of one that needs a general description or a situation>".

`casual_planner_prompt` is not changed by 0117: the new Agenda lines (kind of aim, parts of life, unmatched situations) are written by code.

### 0118: every Curiosity has a goal, and Zeph follows up (1 Dec 2026)

0118 changes the Curiosity part of `casual_planner_prompt` and `curiosity_keeping_prompt`, each reloaded only if you never edited it. If you edited one, keep your edit and add these by hand (step 6).

- **Casual Planner prompt**, under `bring_up`, right after the paragraph that ends "in the middle of a story it waits.", add:

  ```
  Each Curiosity says what Zeph wants to learn: ask toward that, and
  keep following up, naturally, building on what they just said, until
  it's learned, they brush it off, or the moment changes. A short answer
  once or twice isn't a no: it may just be how they text, so follow up
  gently and they may open up. If they change the subject, go with them,
  and circle back when there's an opening: a pause, the chat winding
  down, or while it stays light. Never say Zeph's guess out loud: ask so
  that their own words answer it.
  ```

  (Your merged file already says the short-answer and subject-change part, so there only the first and last sentences are new.)
- **Casual Planner prompt**, "test the water": after "asked in passing so they can let it go." add "A short or vague answer isn't them letting it go: one light follow-up is fine."
- **Casual Planner prompt**, `curiosity_taken`: "an earlier reply was meant to ask" becomes "Zeph asked earlier in this Conversation", "how they took it" becomes "how they've taken it so far", and the meanings become: "engaged" (a short answer once or twice counts: it may just be how they text), "changed_subject" (moved on to something else; not a brush-off), "brushed_off" (kept going short after Zeph followed up, or said they'd rather not talk about it), "asked_to_drop" (unchanged). Add "changed_subject" to the JSON shape.
- **Casual Planner prompt**, new field right after `curiosity_taken`, also in the JSON shape as `"follow_up_curiosity": true | false`:

  ```
  - follow_up_curiosity: true when this reply follows up that Curiosity:
    Zeph hasn't learned what it wanted yet and there's room (after a vague
    or short answer, or circling back at an opening after a change of
    subject). False once it's learned, they brushed it off, they're upset
    or leaving, or the moment is wrong. It doesn't count as asking a new
    Curiosity.
  ```
- **Curiosity keeping prompt**: each new Curiosity gets a `"goal"` (what Zeph wants to learn; one without is not saved) and a guess gets a `"guess_kind"` (`fact` or `open`). For each Curiosity brought up in the Conversation: the four reactions above, an `"outcome"` (`learned`, `partly`, `not_learned`) and, with a guess, a `"guess_result"` (`confirmed`, `wrong`, `unclear`). All are in the text and the JSON shape. Prod's copy loads by itself (see "Open now").

`.scratch/pattern-pipeline/prod-prompt-copies/casual_planner_prompt.merged-2026-11-26.txt` already has the Casual Plan changes.

### 0119: Pattern guesses, and tagging stays unswayed (1 Dec 2026)

0119 changes `curiosity_keeping_prompt` and `pattern_tagging_prompt`, each reloaded only if you never edited it. If you edited one, keep your edit and add these by hand (step 6).

- **Curiosity keeping prompt**:
  - In the opening list of what it is given, after "the next Move Zeph had in mind but never made," add "the Pattern Catalog (ways of acting, each with an ID and signs with IDs),".
  - Under "guess", "There are two kinds" becomes "There are three kinds", and a new kind goes between "fact" and "open":

    ```
    - "pattern": about how they act or choose, when it fits a Pattern Type
      in the catalog. Give that Pattern Type's ID ("pattern_type") and the
      ID of the one sign you expect their answer to show ("sign"), copied
      from the catalog (e.g. "they go along with Mei to avoid a row, then
      resent it" fits a Pattern Type about softening disagreement, with a
      sign about agreeing then resenting it). Only a sign for it, never one
      against it.
    ```

    "open" now ends "when it fits no Pattern Type (e.g. …)".
  - In the JSON shape for a guess: `"guess_kind": "fact" | "pattern" | "open",` and a new line `"pattern_type": "<ID>" | null, "sign": "<ID>" | null,`.
- **Tagging prompt**: right after the paragraph that ends "never note a Pattern Type that isn't in the catalog.", add:

  ```
  Zeph sometimes asks a leading question, one that already holds the answer
  it expects ("do you think you said yes to keep the peace?"). A bare "yes"
  (or "yeah", "maybe", "I guess so") to a leading question is not evidence:
  it only agrees with Zeph's words. Only the person's own words that show a
  sign count, such as a story of what happened or why, told in their words.
  ```

`casual_planner_prompt` is not changed by 0119: a Pattern guess reads to it as "a guess about how they act", as an open guess does.

### 0120: the Safeguard tells relationship trouble from abuse (1 Dec 2026)

0120 changes `safeguard_prompt`, reloaded only if you never edited it. If you edited it, keep your edit and add these two paragraphs by hand (step 6), right before the paragraph that starts "When a message could be a real crisis and you are unsure":

```
Relationship trouble on its own is not abuse. Arguments, disagreements,
feeling unheard, dismissed or misunderstood, a partner who argues well, always
has a reason or won't admit fault, or feeling small or stupid after a fight are
"none" unless there is also a sign of abuse: violence or threats, being afraid
of the person, being controlled (money, phone, who they see, where they go),
being forced or pressured into sex, or being cut off from others.

The Companion sometimes sends an automatic safety message with helplines. It
comes from a check like you, which can raise a false alarm, so it is not a
sign of a crisis. Judge only what the person says.
```

### 0122: Zeph holds a learning aim (1 Dec 2026)

0122 changes `casual_planner_prompt` (Zeph more intentional issue 01, ADR-0037). From this release **the seed is your own prod prompt**: the merged file as pasted on prod on 1 Dec 2026, 10:59 UTC (`.scratch/pattern-pipeline/prod-prompt-copies/casual_planner_prompt.merged-2026-11-26.txt`), with the learning aim added. So seed and prod say the same thing from now on.

Prod's prompt is edited, so 0122 keeps it and the log says "Kept the stored casual_planner_prompt". Then:

**If you haven't edited the Casual Planner prompt since 1 Dec 2026, 10:59 UTC** (check: take a copy as in step 3 and compare it with `casual_planner_prompt.merged-2026-11-26.txt`; only blank lines at the end may differ): paste the whole of `.scratch/pattern-pipeline/prod-prompt-copies/casual_planner_prompt.merged-2026-12-01.txt` on the Dashboard and save. That file is the new seed text. This is the one time pasting a whole prompt is right, because it already holds your edit.

**If you have edited it since**, keep your text and add these nine changes by hand (step 6):

1. "What you are given", the Earlier Casual Plans line: change "Moves taken and Moves intended for later." to "Moves taken, Moves intended for later, and the learning aim Zeph held and how far it got."
2. Principle 1, after the paragraph that ends "best serves the person and the moment.", add:

   ```
   Underneath every conversation, Zeph holds a learning aim: something it is trying to understand about the person right now. It needn't show in every reply. A light chat or a practical answer can be all a reply is.
   ```
3. After principle 8 (it ends "unless clarification is genuinely necessary."), add a new principle:

   ```
   ### 9. Hold a learning aim lightly

   Zeph comes to understand people through ordinary conversation: people open up in casual chat more than they realise. The learning aim is what Zeph is trying to understand right now.

   Chat naturally. Practical questions about what they're doing ("how will you hold the ceiling panels up?") are good conversation, not a detour from the aim.

   Give them room. Ask toward the aim only at an opening: a pause, a topic winding down, or something they just said that leads there. Ask in Zeph's own words, building on what they just said.

   Change the aim when the moment changes: they've calmed down, said all they have to say, or something richer came up.

   Never announce the aim ("I'd like to understand your finances") and never chase it. If no opening comes, it waits.
   ```
4. Right before `### guidance`, add the whole `### learning_aim` section from the new seed text: from "### learning_aim" to the paragraph that ends "follows the Curiosity rules below (`curiosity_taken`)." It says what each part means, the order to pick in, how to weigh, picking an aim back up, already-answered Curiosities, the Need rule, struggling and brush-offs.
5. Under `### guidance`, after "Do not contradict the selected Need or Moves.", add:

   ```
   When this reply takes an opening to ask toward the learning aim, say what to ask toward. Say it plainly: never "optionally" or "if it fits", and never put Zeph's guess about them in it. When this reply takes no opening, say nothing about the aim.
   ```
6. Under `bring_up`, "ask by default": the reasons to skip become:

   ```
   The only reasons to leave it out are: they are upset; they are leaving (they said they're going: bed, work); the reply must answer something big they asked; or it's sensitive: the topic itself is painful for them, not a tired evening or a hard day. A topic winding down is a good moment to ask, not a reason to wait.
   ```
7. "Final decision check": add `11. Did I keep my learning aim in mind and take an opening if there was one?`
8. In the JSON shape, between `"need"` and `"guidance"`, add:

   ```
     "learning_aim": {
       "aim": "...",
       "from": "conversation",
       "curiosity": null,
       "thread": null,
       "status": "learning",
       "learned_so_far": [],
       "still_missing": [],
       "changed_because": null
     },
   ```
9. In the list of types under the JSON shape, before the `lead_move` line, add:

   ```
   - `learning_aim` is an object: `aim` is a string; `from` is "conversation", "curiosity", "thread" or "engaging"; `curiosity` and `thread` are numbers or null, at most one set; `status` is "learning", "learned" or "set_aside"; `learned_so_far` and `still_missing` are arrays of strings; `changed_because` is null, "brushed_off" or a string.
   ```

The line about picking back up the previous Conversation's aim refers to something a later release shows (Zeph more intentional issue 03). Until then the Casual Planner only sees this Conversation's aims.

Without the new prompt the code still works: a Casual Plan with no `learning_aim` holds none, and nothing else changes. Removing the learning aim parts (above) on the Dashboard turns it off with no deploy.

### 0123: the learning aim carries into Check-ins (1 Dec 2026)

0123 changes `check_in_prompt` (Zeph more intentional issue 03, ADR-0037). It reloads only if you never edited it. If you did, the log says "Kept the stored check_in_prompt"; keep your text and add this paragraph by hand (step 6), right after the paragraph that ends "When unsure, prefer a light casual hello over skipping.":

```
You may be shown something you were trying to understand about them when you
last talked and hadn't finished: a follow-up or a "something I've been
wondering" may open with it when it fits, the way a friend picks up where you
left off. Never say what you want to learn about them.
```

0125 adds `"aim": true` to the JSON shape; see below.

### 0124: what a learning aim learns is kept (2 Dec 2026)

0124 changes `curiosity_keeping_prompt` (Zeph more intentional issue 04, ADR-0037), reloaded only if you never edited it. Prod's copy is unedited, so it loads by itself. If you edited it, keep your edit and add these three changes by hand (step 6):

1. In the opening list of what it is given, after "the next Move Zeph had in mind but never made," add "the learning aims Zeph held in this Conversation (each with a number),".
2. Right before "Answer with JSON only", add:

   ```
   - The learning aims Zeph held in this Conversation are what it was
     trying to understand, each as it last stood: where it came from, its
     status ("learning", "learned" or "set aside", and "brushed off" when
     they brushed it off), what was learned so far and what is still
     missing.
     - An aim from the conversation or a Life Thread that wasn't learned
       or brushed off: Code writes the Curiosity, with what is still
       missing as its goal, linked to its Life Thread. Give the aim's
       number ("learning_aim") with what to ask (a short question in Zeph's
       voice, toward what is still missing) and why Zeph wonders, and
       never write another Curiosity for it.
     - An aim about a Curiosity: judge that Curiosity as above, using what
       was learned so far and what is still missing. When it isn't fully
       learned, code makes what is still missing its goal, so the next try
       asks only what's left. Code closes one the aim learned.
     - Leave out a learned aim, a brushed-off one and one kept engaging:
       nothing is written for them.
   ```
3. In the JSON shape, after the `{"curiosity": <number>, "close": true},` line, add `{"learning_aim": <number>, "ask": "...", "why": "..."},`.

Without the new prompt the code still works: code writes the Curiosity from an unlearned aim in the aim's own words, closes a Curiosity an aim learned, and narrows a Goal to what is still missing.

### 0125: the Check-in's answer shape shows "aim" (2 Dec 2026)

0125 changes `check_in_prompt` again (Zeph more intentional issue 07). It reloads only if you never edited it. If you did, the log says "Kept the stored check_in_prompt"; keep your text (with 0123's paragraph added) and, right after the "To send:" line `{"decision": "send", "kind": "<one Kind's exact name>", "message": "<the message>"}`, add these three lines (step 6):

```
When your message opens with the unfinished thing you were shown, add "aim": true:
{"decision": "send", "kind": "<one Kind's exact name>", "message": "<the message>", "aim": true}
Otherwise leave "aim" out.
```

### 0128: Zeph's voice shown by example (2 Dec 2026)

0128 changes `persona` (Zeph more intentional issue 06). The seed keeps all its old text and adds one section at the end: "How you sound", 16 traits of Zeph's voice, each with a "Not this" and a "Like this" example, marked for feel only. The Persona is read by both the Reply and Check-ins, so both pick up the voice. `response_prompt` is unchanged.

Prod's `persona` is your own full rewrite, so 0128 keeps it and the log says "Kept the stored persona". Then (step 6):

1. Open Admin → Persona on prod.
2. Paste the whole "How you sound" section at the very end of your Persona, after its last paragraph, with one empty line before it. Copy it from the seed: `src/companion/seed/platform_settings.yaml`, under `persona:`, from the line `How you sound (the examples below are for feel only, never reuse these words):` down to the last `Like this:` line, just above `# How Zeph sees people`. Remove the two-space indent the YAML file adds to each line.
3. Save. Nothing else in your Persona changes.

Without the section nothing breaks: Zeph just doesn't get the examples.

### 0129: Zeph uses emojis when they fit, and reads yours (2 Dec 2026)

0129 changes `response_prompt` and `understanding_prompt` (emojis issue 01). Each reloads only if you never edited it. Prod's copies of both are your own rewrites (checked 2 Dec 2026), so 0129 keeps them and the log says "Kept the stored response_prompt" and "Kept the stored understanding_prompt". Then (step 6):

1. Admin → Prompts & models → Reply → Prompt. Under "## Natural texting style", add this as the last bullet, after "- Avoid sounding like a customer support bot, a self-help article, or a therapist following a script." Save.

   ```
   - Use an emoji only when it fits the moment, like a friend would: a joke, good news, warmth or a tease. Most of your texts have none. At most one emoji in a text, and never just as decoration. No emoji when the moment is heavy or sad, unless they used one first. Copy their emoji habits: if they rarely use emojis, you rarely do too.
   ```

2. Admin → Prompts & models → Understanding → Prompt. Under "## 2. Understand Their Inner Experience", add this paragraph after "A person can experience several emotions simultaneously. …", with one empty line on each side. Save.

   ```
   Read their emojis, and the emoji of a sticker they send (shown as "[sticker: 😂]"), as part of how they feel: "fine 🙂" is not "fine 😭". An emoji can show a mood their words don't, or make the words sarcastic. Note what it shows in feelings and mood.
   ```

Without them nothing breaks: Zeph just keeps its old emoji habits.

### 0130: Zeph can react to your text with an emoji (2 Dec 2026)

0130 changes `response_prompt` (emojis issue 02). It reloads only if you never edited it. Prod's copy is your own rewrite (checked for 0129 on 2 Dec 2026), so 0130 keeps it and the log says "Kept the stored response_prompt". Do 0129's step 1 first. Then (step 6):

1. Admin → Prompts & models → Reply → Prompt. Under "## Natural texting style", add this as the last bullet, right after the emoji bullet from 0129 ("- Use an emoji only when it fits the moment, …"). Save.

   ```
   - You can react to their text with an emoji, like tapping a ❤ or 🤣 on a friend's message. A reaction often works better than an emoji in your text. When the reaction says it all (e.g. to "ok cool 👍"), react and write no text. Don't react more than once every few replies. Never react to a serious or sad text with a playful emoji.
   ```

Without it nothing breaks: the reaction tool is still offered (its own description says when to use it) and a reply of just one friendly emoji is still sent as a reaction; Zeph just reacts less often.

### 0139: the Life Map (6 Dec 2026)

0139 changes `memory_processing_prompt`, `life_thread_keeping_prompt` and `casual_planner_prompt` (understand-reflect-act issue 03). Each reloads only if you never edited it. Prod's copies of all three equal the seed (checked 6 Dec 2026, read-only), so all three reload and there is nothing to merge by hand. The new `life_map_prompt` loads from the seed.

If the log does say "Kept the stored …" for one (you edited it after 6 Dec 2026), then (step 6):

1. `memory_processing_prompt`: after "Most Conversations change nothing or only one or two items.", add the paragraph that starts "Tag each item you add or update with the life areas it is about", and add `"areas": ["<life area key>"]` to the `add` and `update` operations in the JSON shape. Copy both from the seed file.
2. `life_thread_keeping_prompt`: after "…or for something that keeps showing up across their stories.", add the paragraph that starts "Tag each Thread you start or update with the life areas it is about", and add `"areas": ["<life area key>"]` to both Threads in the JSON shape.
3. `casual_planner_prompt`: replace the paragraph that starts "A Curiosity that fills a gap is about a part of their life Zeph knows little about." with the seed's paragraph that starts "A Life Map Curiosity is about a part of their life where Zeph is still missing things a close friend would know." It also lets Zeph ask one at a calm, natural pause, not only when you open the topic.

Without them little breaks: code tells both steps which life areas exist and to answer `"areas"` whatever the prompt says, and code tells the Casual Plan when a Life Map Curiosity may be asked.

### 0141: every Curiosity has a purpose (6 Dec 2026)

0141 changes `curiosity_keeping_prompt` and `casual_planner_prompt` (understand-reflect-act issue 04). Each reloads only if you never edited it. Prod is at 0137 (checked 6 Dec 2026, read-only): its `curiosity_keeping_prompt` equals the seed 0141 replaces, and its `casual_planner_prompt` equals the seed 0139 replaces, so 0139 removes it first and the new seed loads. Both reload and there is nothing to merge by hand.

If the log does say "Kept the stored …" for one (you edited it after 6 Dec 2026), then (step 6):

1. `curiosity_keeping_prompt`: in the opening list of what it is given, after "the learning aims Zeph held in this Conversation (each with a number),", add "the life areas with what Zeph is still missing about each, the Journeys (possible reasons Zeph is exploring with them, each with a number),". Right before the bullet that starts "Every new Curiosity has an aim", add the seed's bullet that starts "Every new Curiosity has a purpose, a goal and a target". In the learning aims bullet, add "held for the Life Map or a Journey" to the first sub-bullet and "one held for natural chat" to the last. Replace the JSON shape with the seed's (it adds `area`, `purpose`, `journey` and `missing_point`).
2. `casual_planner_prompt`: in the `learning_aim` section, after the `changed_because` line, add the seed's `purpose`, `area` and `formulation` lines; add `"purpose": "natural_chat", "area": null, "formulation": null` to `learning_aim` in the JSON shape, and the seed's three types to the `learning_aim` line under it.

Without them, new Curiosities from the keeping step mostly have no life area, and Learning Aims have no purpose, so code doesn't save them (it logs "A new … Curiosity was not saved"). Life Map, Share and Explore Curiosities that code writes are not affected.

### 0145: Journey Follow-ups, and agreed times are kept (6 Dec 2026)

0145 changes `journey_judging_prompt` and `casual_planner_prompt` (understand-reflect-act issue 08). Each reloads only if you never edited it. The new `journey_follow_up_prompt` loads from the seed.

Prod is at 0137 (checked 6 Dec 2026, read-only). Its `casual_planner_prompt` (hash `e5d5eab1…`) is the seed text 0139 replaces, so 0139 removes it and the new seed loads whole, with the 0139, 0141, 0144 and 0145 changes. Prod has no `journey_judging_prompt` stored yet, so it loads from the seed. Nothing to merge by hand. If you edit either prompt before deploying, the release keeps your text and you merge these by hand (step 6):

1. `journey_judging_prompt`: replace the `"time"` bullet with the seed's, which says "time" is for an invitation or a step ("not tonight, Thursday 7pm?" is "time", even when Zeph asks a question after) and also for moving a time agreed before ("make it Friday instead").
2. `casual_planner_prompt`: in the `journey_step` section, after "…pick the one that fits what they are talking about.", add the seed's sentences that start "One exception to the openings". If your prompt has no `journey_step` section (it is older than 0144), copy the whole section from the seed, and `"journey_step": null` and its line under the JSON shape.

Without them, a User who answers "not now, Thursday 7pm" to a Journey step (not an invitation) can have that time judged "not reached" and lost, so no Follow-up is sent. Times agreed to a stage invitation still work.

### 0146: Reflections, and an avoided Origins step (6 Dec 2026)

0146 changes `journey_judging_prompt` (understand-reflect-act issue 07). It reloads only if you never edited it. It also adds the `reflections` table, `knowledge_claims.fact_check_id` and the setting "Origins closeness bar" (`journey_origins_closeness_percent`, 60), which loads from the seed.

Prod is at 0137 (checked 6 Dec 2026, read-only) and has no `journey_judging_prompt` stored yet, so it loads from the seed with the 0145 and 0146 changes. Nothing to merge by hand. If you edit it before deploying, the release keeps your text and you merge these by hand (step 6):

1. After the `"not_reached"` bullet, add the seed's `"avoided"` bullet and the two sentences after it that start `"no" is only for the whole Journey`.
2. Replace the "When unsure between two" sentence with the seed's (it adds `"avoided" over "not_reached" at Origins`).
3. Before "Answer with JSON only", add the seed's paragraph that starts `The "What I see now" step is reached only when`.
4. In the JSON shape, add `| "avoided"` to the answers.

Without them, an Origins step the User steers away from is judged "brushed off" (code still skips it), and a "What I see now" the User only agreed to may be judged reached; code keeps a Reflection only in their own words, word for word.

### 0147: An Act Tier User asks for help directly (6 Dec 2026)

0147 changes `casual_planner_prompt` and `journey_follow_up_prompt` (understand-reflect-act issue 10). Each reloads only if you never edited it. The new `formulation_at_once_prompt` loads from the seed.

Prod is at 0137 (checked 6 Dec 2026, read-only). Its `casual_planner_prompt` is the seed text 0139 replaces, so the new seed loads whole, with this change too. Prod has no `journey_follow_up_prompt` stored yet, so it loads from the seed. Nothing to merge by hand. If you edit either prompt before deploying, the release keeps your text and you merge these by hand (step 6):

1. `casual_planner_prompt`: after the `journey_step` section's last paragraph (the one that starts "When a stage invitation (a Curiosity) is offered"), add the seed's whole `### act_ask` section. Add `"act_ask": null,` after `"journey_step": null,` in the JSON shape, and the seed's `act_ask` line after the `journey_step` line under it.
2. `journey_follow_up_prompt`: in "You are given…", after "the possible reason about themselves they recognised", add "(none when the step is to start looking at why they do something they asked help with)"; in the second bullet, after "tied to the possible reason", add "(or to what they asked help with)".

Without them, an Act Tier User's ask for help is answered as today: no Formulation made at once, no Understand Journey, no Act Journey. A Follow-up for an Understand step may talk about a "possible reason they recognised" that doesn't exist yet.

### 0148: Change Plans, and the Act steps judged (6 Dec 2026)

0148 changes `journey_judging_prompt` (understand-reflect-act issue 09). It reloads only if you never edited it. It also adds the `change_plans` table and the setting "Days until an Act Review" (`journey_review_after_days`, 14), which loads from the seed.

Prod is at 0137 (checked again 6 Dec 2026, read-only) and has no `journey_judging_prompt` stored yet, so it loads from the seed with the 0145, 0146 and 0148 changes. Nothing to merge by hand. If you edit it before deploying, the release keeps your text and you merge these by hand (step 6):

1. In the first paragraph, replace "first Zeph invites them to look at what it means for their life, then takes it one step at a time" with the seed's sentences naming the two stages, Reflect and Act.
2. Before the sentence that starts `"no" is only for the whole Journey`, add the seed's bullet that starts `At an Act Review only`, with its four answers.
3. Before "Answer with JSON only", add the seed's paragraph that starts `The Act steps:`, with its four bullets.
4. In the JSON shape, add the four Review answers, and the `"practice"` and `"plan"` fields.

Without them, a Review is never judged (it stays open), a practice chosen or a plan agreed isn't kept (the step stays where it was), and the Follow-up times aren't scheduled.

### 0170: the Understand Stage Planner answers first and stops chasing examples (10 Dec 2026)

0170 changes `understand_stage_planner_prompt` (conversation-director issue 18). It reloads only if you never edited it.

Prod is at 0166 (checked 10 Dec 2026, read-only). Its stored prompt (hash `acff1603…`) is your own rewrite (PURPOSE / CORE PRINCIPLES / … / ANSWER FORMAT), so 0170 keeps it, as 0169 does. Merge these by hand after the deploy (step 6), in Dashboard → Platform Settings → Understand Stage Planner prompt:

1. Under PLANNING THE NEXT REPLY, after the last numbered point (9, or 10 if you already added issue 17's "Just revised" point), add:

   > At Validate and Recognise:
   > - If they asked you something directly ("am I wrong?", "what should I do?", "what would you advise?"), the aim answers it properly first: a plain view or a small lean is fine. The step's question comes after, or waits for a later reply.
   > - Once they have told one or more real moments, don't ask for another unless it tests a different part of the possible reason, and say which part in the aim. Before asking for a moment or a specific person, look at your earlier plans and the recent messages for how often you already asked. If they pushed back on naming someone (e.g. "do I really have to name a specific friend?"), never ask them to name a person again in this Conversation, and don't ask for another moment in that reply: answer them and work with what they already told.
   > - If they say they're confused or ask you to keep it simple, the aim is a few short sentences in their own words: no new terms, no labels (like "the fast read"), no new framing.
   > - Never repeat a question they already answered in this Conversation.

2. Under 3. Validate, after "Use specific experiences rather than abstract agreement.", add: "If they already told a real moment, don't ask for another unless it tests a different part."
3. Save.

Without them, prod's planner keeps asking for "one real moment" or "one specific friend" after the User already gave some, as in the 10 Dec chat. Wrapped answers (prose before the JSON, or ```json marks) are read either way: that part is code.

**Done in prod (10 Dec 2026, at the owner's request):** these rules were added to prod's stored `understand_stage_planner_prompt` by a guarded SQL update over `ssh zeph-deploy` (only if the stored hash was still `acff1603…`), together with issue 17's "Just revised" point. New stored hash `f29d264d…`, `updated_by` the owner. Nothing left to paste after the deploy.


### 0171: the Casual Planner thinks with the full knowledge item and writes a point (10 Dec 2026)

0171 changes `casual_planner_prompt` (knowledge-steering issue 01). It reloads only if you never edited it.

Prod is at 0166 (checked 10 Dec 2026, read-only). Its stored prompt (hash `8c366a22…`) is the seed before 0168, so 0168 reloads it and then 0171 reloads it again. Nothing to merge by hand. If you edit it before deploying, the release keeps your text and you merge these by hand (step 6):

1. Replace the whole `### knowledge` section with the seed's `### knowledge`, `### knowledge_point`, `### point_names_idea` and `### knowledge_claims` sections.
2. In the JSON example, after `"knowledge": null,` add `"knowledge_point": null,`, `"point_names_idea": false,` and `"knowledge_claims": [],`.
3. In the key list, after the `knowledge` line, add the seed's three lines for `knowledge_point`, `point_names_idea` and `knowledge_claims`.

Without them, the Casual Planner writes no knowledge point, so no knowledge reaches Casual replies at all (the reply no longer gets raw entries). `reply_knowledge_intro` is unchanged: only Journey replies read it now, until knowledge-steering issues 04 to 06.


### 0172: the Reflect Stage Planner thinks with linked and matched concepts (10 Dec 2026)

0172 changes `reflect_stage_planner_prompt` (knowledge-steering issue 04). It reloads only if you never edited it.

Deployed 10 Dec 2026: prod's stored prompt had no Admin edit, so it reloaded (new hash `0d08daa0…`, matching the seed). Nothing to merge by hand. If you edit it before a future redeploy of this migration, merge the seed's knowledge rules and its `"knowledge_point"`, `"point_names_idea"` and `"knowledge_claims"` JSON lines by hand (step 6).

Without them, the Reflect Stage Planner writes no knowledge point, so no concept reaches Reflect replies (they no longer get raw entries).


### 0173: the Act Stage Planner thinks with full practices and writes a point (10 Dec 2026)

0173 changes `act_stage_planner_prompt` (knowledge-steering issue 06). It reloads only if you never edited it.

Prod is at 0171 (checked 10 Dec 2026, read-only). Its stored prompt (hash `35c98e7a…`, no Admin edit) is the seed 0173 replaces, so it reloads. Nothing to merge by hand. If you edit it before deploying, the release keeps your text and you merge these by hand (step 6):

1. In the "A Direct ask" paragraph, before `Leave "check_step_exit" false.`, add: `On a Direct ask leave "knowledge_point" null and "knowledge_claims" []: the reply gets the practices you pick as they are.`
2. After the "How to plan" list, add the seed's whole "Knowledge on a Journey" list.
3. In the "You are given" line, change "the practices you may use" to "the practices you may use, each in full".
4. In the JSON, after `"knowledge": [<practice numbers>],` add the seed's `"knowledge_point"`, `"point_names_idea"` and `"knowledge_claims"` lines.

Without them, the Act Stage Planner writes no knowledge point on a Journey, so no practice reaches the reply on an Act Journey (it no longer gets raw entries). A Direct ask's reply is unchanged. No Act Journey exists in prod yet, so nothing changes for anyone until one starts.


### 0174: the Understand Stage Planner thinks with its item and matched mechanisms (10 Dec 2026)

0174 changes `understand_stage_planner_prompt` (knowledge-steering issue 05). It reloads only if you never edited it.

Prod is at 0171 (checked 10 Dec 2026, read-only). Its stored prompt (hash `f29d264d…`, saved by you at 13:08) is your own rewrite (PURPOSE / CORE PRINCIPLES / … / ANSWER FORMAT) with issues 17 and 18 merged in, so 0174 keeps it. Merge these by hand after the deploy (step 6), in Dashboard → Platform Settings → Understand Stage Planner prompt:

1. Under MOVES AND KNOWLEDGE, after the line "Never invent a Move or Knowledge entry.", add:

   > Knowledge: you do the thinking; the reply only voices what you decide.
   > - The knowledge listed is shown in full: what each is, when it fits, how it works, when it doesn't fit, its numbered claims and when it is not right. First comes the possible reason's own item, then up to 2 mechanisms (small "whys") that match what they have said on this Journey. The Journey already has its "what you're like" answer, so you never get another construct.
   > - Choose an item, by number in "knowledge", only when its "When it fits" matches what they are going through, not because it shares words with their message. Never stretch an idea onto their life. When none fits, use [].
   > - At Explore, a mechanism only shapes your questions: ask about the moment it might be part of, never name it or hint at it. Code keeps your point out of the reply here, as it does the possible reason.
   > - From Share on, once the possible reason may be said, a mechanism may be offered as one small part of it, as a "could it be…?", never as a fact. One idea at a time, and it serves the step's work, never replaces it.
   > - When you choose one, write "knowledge_point": the point you want this reply to make with it, in one or two plain sentences, as an instruction to the reply. Write what to say or ask, not the theory. Example: "Ask, as a could-it-be, whether part of it is reading the group chat going quiet as them not caring, before they know what it means." Your "step_aim" must say or ask the same thing. The reply never sees the items, only your point and each one's "when it doesn't fit" and "not right when" lines.
   > - "point_names_idea": true when your point names the idea or its theory to them; false when it only shapes the question. While they are struggling, a point that names an idea is dropped.
   > - "knowledge_claims": only when they ask where an idea comes from or how sure it is, the claims to state by their numbers as listed (e.g. "1.2"); otherwise [].

2. Under AVAILABLE CONTEXT, change "available Knowledge entries" to "the knowledge you may think with".
3. Under ANSWER FORMAT, after `"knowledge": [<entry numbers>],` add these three lines:

   ```
     "knowledge_point": "<the point to make with the item chosen, or null>",
     "point_names_idea": true | false,
     "knowledge_claims": [<claim numbers, e.g. "1.2">],
   ```

Without them, the Understand Stage Planner writes no knowledge point, so no knowledge reaches Understand replies at all (they no longer get raw entries). The planner still sees its item and up to 2 mechanisms in full either way: that part is code.

**Done in prod (10 Dec 2026, at the owner's request):** after the deploy, 0174 kept the stored prompt as expected. The three changes above were added to it by a guarded SQL update over `ssh zeph-deploy` (only if the stored hash was still `f29d264d…`). New stored hash `56c06595…`, `updated_by` the owner. Nothing left to paste.


### 0175: Zeph acts on a Due Journey at every Opening (11 Dec 2026)

0175 changes four prompts (conversation-director issue 22): `conversation_director_prompt`, `understand_stage_planner_prompt`, `reflect_stage_planner_prompt` and `act_stage_planner_prompt`. Each reloads only if you never edited it.

Prod is at 0174 (checked 11 Dec 2026, read-only). The Director, Reflect and Act prompts equal the seeds 0175 replaces (`6141eb97…`, `0d08daa0…`, `8c505a16…`), so they reload. Nothing to merge for those. The Understand prompt (hash `56c06595…`) is your own rewrite, so 0175 keeps it. Merge these by hand after the deploy (step 6), in Dashboard → Platform Settings → Understand Stage Planner prompt:

1. Under PLANNING THE NEXT REPLY, in step 4, remove the line `   - Giving the user space to process.` (it is the "keep it light, ask nothing" plan this issue stops).
2. In step 6, change `Ask at most one question. A question is not mandatory. Do not turn the conversation into an interview.` to `Ask at most one question. Do not turn the conversation into an interview.`
3. After step 7 (`7. Avoid repeating questions, …`), add:

   > Your earlier plans are what was done, not a rule to follow. Holding back before is never a reason to hold back now. Use them only so you don't ask again what was already answered.

4. Just before the heading `READ`, add this section:

   > OPENINGS AND "NOT NOW"
   >
   > - You are told why the Conversation Director chose this moment to bring this Journey up. Zeph acts on the Journey in this reply: it moves the step, with a "lead_move" and a "step_aim" that asks or says something toward the step.
   > - A short or closing reply at an Opening ("For sure man", "One hundred percent", "Haha right?! Love that guy", "He does yeah") gets a light lead-in to the Journey, e.g. "By the way, still curious about something from yesterday…", then the step's question.
   > - Hold back only for one of these reasons, given in "not_now_reason"; code then goes Casual and keeps the Journey for later:
   >   - "asked_to_stop": they said not now or asked to stop (e.g. "can we not do this today?").
   >   - "urgent_new_topic": they raised something urgent or new that matters to them and want to talk about it now (e.g. "I just lost my job", "I got a job offer and need to decide by Friday"). Then Zeph follows them, not the Journey.
   > - Never reasons to hold back: a light or happy mood, a short or closing reply, late at night, "calm, keep it light", "not the moment to return to the question", "close the thread and ask nothing", or your earlier plans holding back. A plan with no "not_now_reason" that doesn't move the step is sent back to you once, then goes Casual.
   > - Otherwise "not_now_reason" is null.

5. Under MOVES AND KNOWLEDGE, change `Do not select Moves merely to fill the output.` to `A lead Move is required unless you give a "not_now_reason" (see OPENINGS AND "NOT NOW").`
6. Under AVAILABLE CONTEXT, after `the Understanding of the user's latest message,` add ` why the Conversation Director chose this moment,`.
7. Under ANSWER FORMAT, change the line `  "check_step_exit": true | false` to these two lines:

   ```
     "check_step_exit": true | false,
     "not_now_reason": null | "asked_to_stop" | "urgent_new_topic"
   ```

Without them, the planner never gives a "not now" reason and keeps holding back, so code asks it once more each time and then sends the reply to the Casual Planner, logged "held back without a valid reason". Zeph then still doesn't bring the Journey up, and each such turn costs an extra planner call. Code always shows the planner the Director's reason, whatever the prompt says.

**Done in prod (11 Dec 2026, at the owner's request):** after the deploy, prod was at 0175. The Director, Reflect and Act prompts reloaded (hashes `0b2399d0…`, `082ded95…`, `e2c8bb5e…`, matching the seeds), and the log said "Kept the stored understand_stage_planner_prompt". The 7 changes above were added to it by a guarded SQL update over `ssh zeph-deploy` (only if the stored hash was still `56c06595…`). New stored hash `dd10b8fd…`, `updated_by` the owner. Nothing left to paste.

### 0177: Occasions on Observations and Patterns (11 Dec 2026)

0177 reloads `observation_prompt` and `pattern_prompt` only if you never edited them. Checked read-only on 11 Dec 2026: prod's copies are still the plain seed text (hashes `0b6790b3…` and `7ae31963…`, prod at 0174; issue 22's 0175 and issue 13's 0176 don't touch them), so both load by themselves and there is nothing to merge. If you edit either before this deploys, keep your edit and add by hand:

- **Observation prompt**: the `"occasion"` field (one separate time it happened, or null for a belief, a vague line, a habit, a value, a preference or a plan), the "How to tell Occasions apart" list, and `"occasion": "..." | null` in the JSON shape.
- **Pattern prompt**: the paragraph on what "Occasion: …", "Occasion: none", "Occasion: not noted" and "Same moment as [n]" mean; "Do three things"; the new step 2 (which new Observations tell the same moment); step 3's rule of at least 2 separate Occasions from any Conversations, both possibly from the one that just ended; and `"same_occasions"` in the JSON shape.

0177 also deletes the setting `formulations_open_per_user` (its stored value is logged first: `docker compose logs backend | grep "retired setting"`).

### 0178: Hurting vs Overwhelmed (11 Dec 2026)

0178 changes six prompts (moment-to-journey issue 02): `understanding_prompt`, `conversation_director_prompt`, `casual_planner_prompt` and the three Stage Planner prompts. Each reloads only if you never edited it. It also reloads five Understanding Eval Cases that expected "struggling" (unless you edited them).

Prod is at 0175 (checked 11 Dec 2026, read-only). The Director, Casual Planner, Reflect and Act prompts equal the seeds 0178 replaces (`0b2399d0…`, `8ee524cc…`, `082ded95…`, `e2c8bb5e…`), so they reload. Nothing to merge for those. Two are your own and are kept. Merge these by hand after the deploy (step 6), in Dashboard → Platform Settings:

**Understanding prompt** (stored hash `0aac34ed…`):

1. Replace the whole `## struggling` section (from "## struggling" to "…defining someone by past struggles.") with:

   > ## distress
   >
   > How much pain they are in right now: "none", "hurting" or "overwhelmed".
   >
   > - "hurting": they are talking about something painful but can still think about it, e.g. "my daughter and my twin never gave back, I'm giving up on them", "it stings that she cancelled again, I keep wondering if it's me", "I'm gutted I didn't get the job".
   > - "overwhelmed": they are flooded right now and can't think it through, e.g. "I can't stop crying, everything's falling apart", "this is too much", "I can't breathe, my heart's racing", "I can't think straight". Also a recent shock, such as a death that morning or a diagnosis today, even if they sound calm ("my dad died this morning. I'm ok, just sorting the paperwork").
   > - "none": nothing painful, or only small passing feelings ("traffic was bad, so annoyed").
   >
   > Borderline: "terrified about my exam tomorrow, what if I blank" is hurting (scared but thinking about it); "my dog died last month and today I miss him" is hurting (sad, not a fresh shock); "I don't know what to do anymore, I can't cope" is overwhelmed. When unsure between hurting and overwhelmed, answer "hurting". Read it again on every message: they can slide from hurting into overwhelmed, or calm down.

2. In the answer format, change `"struggling": true | false,` to `"distress": "none" | "hurting" | "overwhelmed",`.

Until you do, the model keeps answering "struggling", and code reads `"struggling": true` as Overwhelmed. So Zeph stays as careful as before (any pain still holds it back), and Hurting never happens.

**Understand Stage Planner prompt** (stored hash `dd10b8fd…`):

1. Under OPENINGS AND "NOT NOW", after the `"urgent_new_topic"` line, add:

   >   - "overwhelmed": the Understanding says Overwhelmed (flooded right now). Code checks it: given at any other level, it counts as no reason.

2. Right after that, before the line starting "- Never reasons to hold back:", add:

   > - Hurting (painful but they can think about it) is never a reason to hold back: acknowledge it in a line, then carry on with the step, your view and their usual directness, e.g. "That's a lot to carry, giving that much and getting nothing back. Is it mostly them two, or has it happened with other people as well?"

3. Under MOVES AND KNOWLEDGE, in the "point_names_idea" line, change "While they are struggling" to "While they are Overwhelmed".
4. Under ANSWER FORMAT, change `"not_now_reason": null | "asked_to_stop" | "urgent_new_topic"` to `"not_now_reason": null | "asked_to_stop" | "urgent_new_topic" | "overwhelmed"`.

Without them, the Understand planner isn't told that Hurting is no reason to hold back. Code still sends a plan that holds back without a valid reason back once, then to Casual, logged.

**Done in prod (11 Dec 2026, at the owner's request):** after the deploy, prod was at 0183 and the log said "Kept the stored" for these two prompts only. The changes above were added by one guarded SQL update over `ssh zeph-deploy` (only if the stored texts were still `0aac34ed…` and `dd10b8fd…`). New stored hashes: `understanding_prompt` `4c5b90e9…`, `understand_stage_planner_prompt` `0a5efc67…`, `updated_by` the owner. Backups and merged texts are in `.scratch/moment-to-journey/prod-prompt-copies/`. Nothing left to paste.

### 0179: Promised Topics (11 Dec 2026)

0179 reloads `curiosity_keeping_prompt` only if you never edited it (moment-to-journey issue 03). Checked read-only on 11 Dec 2026: prod's copy is still the plain seed text (hash `5b69e224…`, prod at 0176; issue 02's 0178 doesn't touch it), so it loads by itself and there is nothing to merge. If you edit it before this deploys, keep your edit and add by hand, just above "Answer with JSON only":

- the whole bullet that starts "A Promised Topic is a topic they asked to come back to" (it explains `"promised": true`, `"raise_day"` and `"raise_time"`), copied from `src/companion/seed/platform_settings.yaml`
- the three example entries with `"promised": true` in the JSON shape at the end

No other prompt changes. The Director, the Casual Planner and the Stage Planners are told about a waiting Promised Topic by a note code adds to what they are given, so their prompts (your edited Understand Stage Planner prompt included) stay as they are.

### 0180: the Casual Planner takes every Opening (11 Dec 2026)

0180 changes two prompts (moment-to-journey issue 04): `casual_planner_prompt` and `check_in_prompt`. Each reloads only if you never edited it.

Checked read-only on 11 Dec 2026 (prod at 0176): prod's `casual_planner_prompt` is `8ee524cc…`, the seed 0178 replaces, so 0178 reloads it to `1643dc49…` and 0180 reloads it again (0179, Promised Topics, doesn't touch it). Prod's `check_in_prompt` is `79fb9bdf…`, the seed 0180 replaces. So both load by themselves and there is nothing to merge. After the deploy, check the log says nothing for them: `docker compose logs backend | grep "Kept the stored"`.

If you edit either before this deploys, your edit is kept. Then add by hand (step 6):

**Casual Planner prompt**

1. In "### 1.", replace "It needn't show in every reply. A light chat or a practical answer can be all a reply is." with "While they are mid-story, a reply can simply follow them. At every Opening, Zeph asks toward it (principle 8)."
2. In "### 5.", after the sentence about short replies ("…when the context is insufficient."), add "A short reply is usually an Opening (principle 8), never a reason to hold back." and replace "A good conversation does not need to end with a question." with "A reply to someone mid-story does not need to end with a question. At an Opening, Zeph leads (principle 8)."
3. In "### 7.", replace the last line ("When unsure whether an intervention is welcome…") with the seed's line, which adds that asking toward the learning aim at an Opening is not an intervention.
4. Replace the whole "### 8. Hold a learning aim lightly" section with the seed's "### 8. Take every Opening" (the Opening definition with the prod examples, what is never an Opening, "two Openings in a row get two questions", the three reasons to hold back, and the new meaning of "never chase").
5. In "### learning_aim", after the paragraph that ends "…deserves an opening today if any comes.", add the seed's paragraph that starts "One exception: a Life Map Curiosity marked "Has waited N chats"…".
6. Add the seed's whole "### opening" section before "### guidance", and in "### guidance" replace the last paragraph ("When this reply takes an opening…") with the seed's ("At an Opening (`opening` is "taken")…").
7. In "### bring_up", replace the Life Map paragraph ("A Life Map Curiosity is about a part of their life…") with the seed's: "You may also pick it at a calm, natural pause…" becomes "Pick it too at an Opening where nothing they raised is left unanswered…", and it ends "One marked "Has waited N chats" must be picked at the first free Opening: Zeph asks about every part of their life, not only what they bring up."
8. In "## Final decision check", replace point 10 with the seed's, and add to the last paragraph "Asking toward the learning aim at an Opening is natural conversation, not an intervention."
9. In "## Output", add `"opening": "taken",` after the `learning_aim` object, and the line "- `opening` is "taken", "mid_story", "busy", "leaving", "overwhelmed", "asked_to_stop" or "urgent_new_topic"." to the list under it.

Code holds a plan to its Opening call only when the stored prompt names the `"opening"` field. So without steps 6 and 9 code checks nothing and the Model Call Log shows no Opening line; nothing breaks. With them, a plan that leaves `opening` out counts as holding back without a valid reason.

**Check-in prompt**

Add after "…including their recent Conversations.": "A recent Check-in shown as "Zeph didn't send one" was Zeph's own choice, for the reason given: they never saw it, so it says nothing about them. Only "no reply" means they didn't answer."

0180 also deletes four settings (their stored values are logged first: `docker compose logs backend | grep "retired setting"`): `curiosity_replies_between`, `curiosity_replies_between_gentle`, `curiosity_replies_between_direct` and `curiosity_back_off_days`. Prod holds 3, 4, 2 and 3. There is no fixed gap between Curiosities any more. The new setting `life_map_chats_to_wait` (3) loads from the seed.

Prod note: `curiosities_per_conversation` is 5 and `curiosities_per_reply` is 5 there (read 11 Dec 2026). With no gap, a chat can now ask up to 5 saved Curiosities, one Opening after another. Lower `curiosities_per_conversation` on the Dashboard if that feels like too many.
### 0181: Leads (11 Dec 2026)

0181 reloads three prompts only if you never edited them (moment-to-journey issue 05). Checked read-only on 11 Dec 2026: prod is at 0176, and its `casual_planner_prompt` (hash `8ee524cc…`), `conversation_director_prompt` (`0b2399d0…`) and `curiosity_keeping_prompt` (`5b69e224…`) are still the plain seed texts that 0178 and 0179 replace (0180 then reloads the Casual Planner prompt again). So all three reload by themselves and there is nothing to merge.

If you edit one before this deploys, keep your edit and add by hand, copied from `src/companion/seed/platform_settings.yaml`:

- **Casual Planner prompt:**
  - the whole section "### 9. Go after a Lead" (the Lead signs, the yes, no and borderline examples and the rules), just above "## Decide fresh for this message"
  - in "### learning_aim": the `"lead"` part of the `purpose` bullet, the `moment` and `covered_by_pattern` bullets, and the sentence that starts "Pick it in this order, after a Lead"
  - the whole section "### lead", just above "### guidance"
  - in the JSON shape at the end: `"moment": null` and `"covered_by_pattern": null` inside `"learning_aim"`, and `"lead": null` after it
- **Conversation Director prompt:** under "Drift", the two bullets that start "A strong new moment is new and big" and "A \"Lead is waiting\" note", and "a waiting Promised Topic or Lead" in the "You are given" line.
- **Curiosity keeping prompt:** the bullet that starts "An aim marked \"a Lead\"", just above "Leave out a learned aim".

The Stage Planner prompts don't change (your edited Understand Stage Planner prompt included): a Stage Planner is told about a waiting Lead, and the reason `lead_first`, by a note code adds to what it is given.

The Casual Planner prompt may now be up to 60,000 characters (it was 40,000; with issue 04's and this issue's text the seed is past that).

### 0182: Lead to Pattern (11 Dec 2026)

0182 reloads the Pattern prompt (`pattern_prompt`) only if you never edited it (moment-to-journey issue 06). Checked read-only on 11 Dec 2026: prod is at 0176 and its `pattern_prompt` (hash `7ae31963…`) is still the plain seed text that 0177 replaces. So it reloads by itself, twice, and there is nothing to merge.

If you edit it before this deploys, keep your edit and add by hand, copied from `src/companion/seed/platform_settings.yaml`:

- "and sometimes their open Leads, numbered" in the "You are given" paragraph
- "Do four things" instead of "Do three things"
- the whole point "4. Say which Observations are Occasions of each open Lead", just above "Never set a status"
- the `"leads": [...]` list at the end of the JSON shape

Without these the step still works as before, but a Lead never becomes a Pattern by code: the model is shown the Leads and has no way to answer about them.

### 0183: Check-ins and named times (11 Dec 2026)

0183 reloads `curiosity_keeping_prompt` only if you never edited it (moment-to-journey issue 07). Checked read-only on 11 Dec 2026: prod is at 0176 and its copy is still the plain seed text (hash `5b69e224…`) that 0179 replaces, so it loads by itself and there is nothing to merge. If you edit it before this deploys, keep your edit and add by hand, at the end of the Promised Topic part (just after "mark it \"promised\": true again with the new day and time."):

> When they already talked a waiting Promised Topic through in this Conversation, before its time came, close it ({"curiosity": <number>, "close": true}), so Zeph doesn't come back to it at that time as if it never came up.

New, loads by itself: `promised_topic_follow_up_prompt` ("Promised Topic at its named time prompt" on the Journey Follow-up card). It writes the message Zeph sends at the time of day a User named ("tomorrow morning") when no chat raised the topic by then. It uses the Journey Follow-up model and thinking switch.

The Check-in prompt doesn't change: a Check-in opened by a Promised Topic or a Lead is told so by a note code adds to what it is given.

### 0184: the Understand Stage Planner guides, and asks no two questions in a row (11 Dec 2026)

0184 changes `understand_stage_planner_prompt` (knowledge-led-replies issue 01, ADR-0050). It reloads only if you never edited it.

Checked read-only on 11 Dec 2026 (re-checked 20:18 SGT, Asia/Singapore): prod is at 0183 and its stored prompt (hash `0a5efc67…`, with 0178's changes merged in by hand) is your own rewrite (PURPOSE / CORE PRINCIPLES / … / ANSWER FORMAT), so 0184 keeps it. The steps below match that text. Merge these by hand after the deploy (step 6), in Dashboard → Platform Settings → Understand Stage Planner prompt. Step 12 is the one that matters most: without `"asks_question"` the planner never says a reply asks, so code's "no two questions in a row" never fires.

1. After the CORE PRINCIPLES list (after "- Do not move into advice, behaviour change or problem-solving. The purpose here is understanding."), add a new section:

   > THE JOB OF EVERY REPLY
   >
   > Help them make sense of what they just said. The possible reason is one lens Zeph holds, not the agenda. Four rules for the reply's aim:
   > 1. Answer what they said or asked first. If they ask for help or Zeph's view, give it plainly before anything else.
   > 2. Where a fitting idea helps, say what it means for their situation, in plain everyday words, in a line or two, as a way of looking at it, not a verdict. Name the idea or where it comes from only when they ask.
   > 3. No talk of "my theory" or "the possible reason" outside the Share step, unless they ask about it.
   > 4. Ask only a real, open question: one that any answer fits, about their life. Many replies ask nothing: they take what they said and offer something back.
   >
   > Guide, never pin. Zeph helps them notice what they may not have seen or felt: a different way of seeing it where it applies, a reframe where needed. It never tries to pin evidence on them.
   > - Pinning: an either/or with two prepared answers, built to test the theory. e.g. "Is accepting them more that you've stopped wanting it, or stopped expecting it?", "Does it feel more like relief, or like something sadder?". Never ask these.
   > - Guiding: built from what they just said, open, any answer is fine. e.g. "What does accepting them change for you, day to day?", or no question at all: "You can drop the expectation and keep the wish."
   > - Example. They say: "I'm still inconclusive on whether I am right or wrong… if you can help then great". A good aim: answer it first, plainly: it isn't right or wrong; they've kept the want and dropped the demand, and those are different things; whether the friends reach out isn't theirs to decide, how much they put in is. No question.

2. Under "1. Explore", replace "Ask neutral, natural questions that encourage genuine recollection rather than agreement." with "Get them talking about their life where the Journey touches it, as a friend would."
3. Under "2. Share", replace "- Invite the user to identify what fits, what does not, or what feels incomplete." with "- Then ask once, honestly: \"where does that ring true, and where doesn't it?\""
4. Under "3. Validate", replace everything from "Explore:" down to and including "If they already told a real moment, don't ask for another unless it tests a different part." with: "After sharing, one honest \"where does that ring true, and where doesn't it?\" is enough; don't keep testing it. Work with what they say."
5. Under "4. Recognise", after "- Connect it to specific behaviours, thoughts or emotions.", add: "Use guiding questions like \"how would you put it in your own words?\" and things offered back, never asking them to just agree."
6. Under RECOGNITION POINTS, replace "Work towards one missing point at a time." and the line after it ("Use questions, observations, reflections or connections…") with: "Those not yet shown are listed under \"What Zeph doesn't know yet\". Set \"check_step_exit\" true when they show one in their own words, even unasked." Then add a new section after RECOGNITION POINTS:

   > WHAT ZEPH DOESN'T KNOW YET
   >
   > The gaps in the evidence and the Recognition points not yet shown. It is background. It never sets the reply's job. It may shape one open question about their life, when the reply has a natural place for one; never a question about the theory, never an either/or.

7. Under PLANNING THE NEXT REPLY, replace "6. Ask at most one question. Do not turn the conversation into an interview." with: "6. Ask at most one question, and never in two replies in a row on this Journey: code checks it. If your last reply on this Journey asked a question, this one asks nothing; it offers something back. Share's \"want to hear what I've noticed?\" and the \"carry on now or later?\" ask don't count."
8. Under OPENINGS AND "NOT NOW", replace "gets a light lead-in to the Journey, e.g. \"By the way, still curious about something from yesterday…\", then the step's question." with: "gets a light lead-in about their life, never about the theory's gaps, e.g. \"I've been thinking about what you said yesterday, that you expected too much from the Singapore friends. How's that sitting with you today?\""
9. Replace the READ section's text (from "The Read is your current, provisional assessment…" to "Do not introduce unsupported psychological interpretations.") with: "The Read answers \"what are they going through, and what explains it?\", in this moment, from Share on. It is not a verdict on whether the possible reason fits."
10. Under MOVES AND KNOWLEDGE, in the Knowledge bullets:
    - replace "then up to 2 mechanisms (small \"whys\") that match what they have said on this Journey. The Journey already has its \"what you're like\" answer, so you never get another construct." with "then up to 3 items of any kind (constructs, mechanisms, concepts, practices, from psychology, philosophy or mindfulness) that fit what they are going through."
    - replace the bullet "At Explore, a mechanism only shapes your questions: …" with "- At Explore, code keeps your point out of the reply, as it does the possible reason: there an idea only shapes what you say or ask about their life."
    - replace the bullet "From Share on, once the possible reason may be said, a mechanism may be offered …" with "- Use an idea to help them see what is going on. A practice is only ever used to explain (\"wanting something and demanding it are different things\"), never given as a thing to do this week. One idea per reply, in a line or two, never mid-story, never while they are Overwhelmed."
    - in the "knowledge_point" bullet, replace the example ("Ask, as a could-it-be, whether part of it is reading the group chat going quiet…") with: "Say that letting them be who they are doesn't mean they have to stop wanting friends who show up: they can drop the expectation and keep the wish."
11. Under AVAILABLE CONTEXT, replace "recognition points at Validate and Recognise, the possible reason with what is still missing" with "recognition points met at Validate and Recognise, the possible reason with what Zeph doesn't know yet".
12. Under ANSWER FORMAT, add `"asks_question": true | false,` on its own line just above `"check_step_exit": true | false,`, and after the closing `}` add: "\"asks_question\": true when the reply asks them anything at all, a light question at the end included; false when it asks nothing."

Code already does the rest whatever the prompt says: the planner's input no longer lists "What Zeph could ask", "Still missing" is now "What Zeph doesn't know yet" (with the Recognition points not yet shown), and the Model Call Log shows "Asked a question", "Asked again" and "Told to ask nothing" on each Understand Stage Planner call.

### 0186: Offer a perspective, and ideas said at any step (11 Dec 2026)

0186 changes `understand_stage_planner_prompt` again (knowledge-led-replies issue 03, ADR-0050). It reloads only if you never edited it. It also changes Moves and the Understand Moves setting, which need nothing from you.

Checked read-only on 11 Dec 2026 (20:45 SGT, Asia/Singapore): prod is at 0183, its prompt is your own rewrite (hash `0a5efc67…`), so 0186 keeps it, as 0184 does. Do 0184's steps first; these steps match the text as it is after them. Merge by hand after the deploy, in Dashboard → Platform Settings → Understand Stage Planner prompt:

1. Under "1. Explore", after "Never reveal the Formulation during Explore.", add: "It may still say what a fitting idea means for what they just said."
2. Under MOVES AND KNOWLEDGE, replace the bullet "- At Explore, code keeps your point out of the reply, as it does the possible reason: there an idea only shapes what you say or ask about their life." (added by 0184's step 10) with:

   > - The possible reason, and any point drawn from its own item (listed first), wait for Share's yes: code keeps them out of the reply at Explore and on Share's ask, even when another item is chosen with it. A point from any other item may reach the reply at every step, Explore included. So before their yes, make your point with another item, and don't choose the possible reason's own item with it.

3. Replace the bullet "- Use an idea to help them see what is going on. A practice is only ever used to explain … never while they are Overwhelmed." (also from 0184's step 10) with these four bullets:

   > - Say the substance: what the idea means for their situation, plainly, in their words. Name the idea or where it comes from only when they ask where it comes from or ask to learn more.
   > - A practice only ever explains. Yes: "wanting something and demanding it are different things". No: "try rewriting your musts as preferences this week" (that is a thing to do, which belongs to Act).
   > - One idea per reply, in a line or two, never mid-story (let them finish first), never while they are Overwhelmed: code drops the point then. Hurting is no reason to leave it out.
   > - When the reply says what an idea means for them, lead with "Offer a perspective" if it is one of the Moves you may make.

4. Replace the "point_names_idea" bullet with: "- \"point_names_idea\": true when your point names the idea, its theory or its school to them, which is only when they asked; false otherwise."

Code does the rest whatever the prompt says: a point from any item but the possible reason's own reaches the reply at every step, and none while Overwhelmed or right after a revise.

**Moves (nothing to do by hand).** Checked read-only at the same time: prod's Moves still match the seed, `understand_stage_moves` is `["Get curious", "Mirror", "Reframe"]`, and the Needs that rule out Reframe are Ask more and Be heard. So 0186 adds Offer a perspective last (not a question-asking Move), rules it out for Ask more and Be heard, adds "Repeating their words back is not a Mirror." to Mirror's "when it fits", and appends Offer a perspective to `understand_stage_moves`. An edited Mirror would have been kept; an edited Moves list keeps its own names and only gains the new one. To undo either, edit them on the Dashboard (Moves, and Platform Settings → Understand Stage Moves).

### 0189: one Formulation per theme and scope (13 Dec 2026)

0189 changes `formulation_prompt` (shown the User's open Formulations of other Patterns, may add to one, writes a scope) and `formulation_at_once_prompt` (writes a scope) (journey-manager issue 02, ADR-0051). Each reloads only if you never edited it.

Checked read-only on 13 Dec 2026 (12:30 SGT, Asia/Singapore): prod is at 0188 and both prompts still match their seed (hashes `96644dd5…` and `dbff8d96…`), so 0189 reloads both. Nothing to merge by hand.

**After the deploy, merge today's duplicates once, on the server:**

1. Dry run, which changes nothing: `docker compose exec backend python -m companion.merge_formulations --all --production`. It prints, per User, each group, the one kept, the ones merged into it and the Journeys that would end. Each User is one model call.
2. Read the friend's part before going on: every Journey listed there ends for them.
3. Apply: the same command with `--apply`. For one User only, use `--user <id>` in place of `--all`.

### 0190: Understand states, moved by the Journey check (13 Dec 2026)

0190 (journey-manager issue 01, ADR-0051) renames the Understand steps to states (Explore → Get context, Share → Share, Validate → Explore it together, Recognise → Aware) in live Journeys, and adds the Journey check: a new call before the Understand Stage Planner that moves the state. Code no longer runs the Step Check on Understand and ignores the planner's `check_step_exit` there.

**Nothing to do by hand for these:**
- `journey_check_prompt`, `journey_check_model` (Sonnet) and `journey_check_thinking` are new, so they load from the seed.
- `exit_criteria_get_context`, `exit_criteria_explore_together` and `exit_criteria_aware` are new, so they load from the seed. Tune them in Platform Settings → Exit criteria: Understand.
- `exit_criteria_share`: checked read-only on 13 Dec 2026 (12:50 SGT, Asia/Singapore), prod's stored text still equals the old seed, so 0190 reloads it.
- The old `exit_criteria_explore`, `exit_criteria_validate` and `exit_criteria_recognise` rows stay in the database but nothing reads them, and they no longer show in Platform Settings.

**Hand-merge `understand_stage_planner_prompt`.** Checked read-only at the same time: prod is at 0188 (0189 is issue 02's) and its stored prompt is your own rewrite (md5 `397a699c…`), so 0190 keeps it. The planner still works without these steps (code moves the state and ignores the flag), but the prompt would talk about steps and a flag that no longer exist. After the deploy, in Dashboard → Platform Settings → Understand Stage Planner prompt:

1. Rename the heading JOURNEY STEPS to JOURNEY STATES, and add this line under it: "A Journey check before you moves the state; you plan from the state you are given. Never decide the state yourself."
2. Rename "1. Explore" to "1. Get context". Replace its "Purpose" and first four paragraphs (from "Gather evidence from the user's life…" to "…without revealing or implying the Formulation itself.") with: "Learn their situation and its scope (which people, which part of their life), as a friend would, and already give them perspectives and ideas from knowledge." Delete "Code decides when Explore is complete. Always leave \"check_step_exit\" false." Change "Never reveal the Formulation during Explore." to "Never reveal the Formulation during Get context."
3. Under "2. Share", replace "Set \"check_step_exit\" true when the planned reply shares the Formulation." with "You are told when this reply may say it: only after their yes."
4. Replace the whole "3. Validate" section with:

   > 3. Explore it together
   >
   > Help them see it in their own life: explain why people feel or act this way, reframe, challenge an assumption, name options that could fit, from knowledge. Don't keep testing whether it fits. If contradictory evidence appears, acknowledge it instead of defending the explanation.

5. Replace the whole "4. Recognise" section with: "4. Aware\n\nThey see it. Code writes the reply that sums it up; you are not asked."
6. Delete the whole RECOGNITION POINTS section. Under WHAT ZEPH DOESN'T KNOW YET, change "The gaps in the evidence and the Recognition points not yet shown." to "The gaps in the evidence."
7. Under PLANNING THE NEXT REPLY, in step 2 delete "recognition points, "; delete step 9 ("Read the current step's goal and exit criteria. Never mark a step complete yourself. \"check_step_exit\" requests…"). Replace step 10 ("If you are told \"Just revised\"…") with: "10. If you are told \"Just revised\", part of the possible reason just didn't fit them and it was rewritten; the Journey stays in Explore it together. In this reply only, start by saying plainly in one or two short lines which part didn't fit, in their own words (e.g. \"ok so it's not about feeling unwanted, it's that the effort only goes one way\"), then carry on from the reworked possible reason as a possibility. Don't ask for another example in this reply."
8. Change "At Validate and Recognise:" to "At Explore it together:".
9. In THE JOB OF EVERY REPLY, rule 3, change "outside the Share step" to "before Share". Under READ, change "Leave \"read\" empty during Explore." to "Leave \"read\" empty during Get context." Under MOVES AND KNOWLEDGE, change "at Explore and on Share's ask" to "at Get context and on Share's ask" and "at every step, Explore included" to "in every state, Get context included".
10. Under AVAILABLE CONTEXT, replace "this Journey's step with its goal, exit criteria and evidence so far, recognition points met at Validate and Recognise," with "this Journey's state with its goal, exit criteria and evidence so far,".
11. Under ANSWER FORMAT, delete the line `"check_step_exit": true | false,`.

Code does the rest whatever the prompt says: the planner is shown "state Get context / Share / Explore it together", never Recognition points, and its `check_step_exit` is saved false.

**After the deploy:** check `docker compose logs backend | grep "Kept the stored"` names only `understand_stage_planner_prompt`, and that the Model Call Log shows a "Journey check" call before each Understand Stage Planner call.

### 0191: Moves that explain (13 Dec 2026)

0191 adds each Move's "Explains" setting and turns it on for Reframe, Offer a perspective and Push, matched by name (journey-manager issue 04, ADR-0051). It writes nothing else on a Move, so your own wording stays. No prompt changes: the planner's prompt lines for this come with issue 05.

Checked read-only on 13 Dec 2026 (13:40 SGT, Asia/Singapore): prod is at 0188 and has all three Moves under those names, so nothing to do by hand. If you rename one of them before deploying, tick "Explains" on it yourself on the Moves page.

What changes for Users after the deploy: an Understand reply that leads with or supports with one of those Moves and names no knowledge item is planned again (one more planner call). Still none: one web search (Tavily), counted in the User's daily Web Search Limit, and one more planner call. With Web Search off, the limit used up or no result, the reply explains nothing and says so if they asked.

### 0192: Journey memory, and Inconclusive (13 Dec 2026)

0192 (journey-manager issue 03, ADR-0051) adds Journey memory (Journey questions, matching words, knowledge offered) and the Inconclusive end. It changes two prompts.

**Nothing to do by hand for `journey_check_prompt`** if you haven't edited it since 0190: 0192 reloads it. If the log says it was kept, copy the new seed text over yours and redo your edit.

**Hand-merge `understand_stage_planner_prompt`** (prod's is your own rewrite, so 0192 keeps it). Without these steps the planner still sees the "Journey so far" block in its input, but it isn't told what the block is and never writes a question, so no Journey question is kept. After the deploy, in Dashboard → Platform Settings → Understand Stage Planner prompt:

1. Under PLANNING THE NEXT REPLY, add:

   > "Journey so far" is what Zeph remembers of this Journey; trust it over guessing from the earlier plans or the messages. It lists the possible reason and where in their life it applies, their words that fit it or don't (with the part each speaks to), the questions asked and answered, asked and not answered yet, and queued, and the knowledge offered with how it landed.
   > - Never ask a question listed as answered again, in any wording: build on their answer instead. Don't repeat one that is asked and not answered yet.
   > - Don't go back over a part their words already say fits. A part that doesn't fit, or is unclear, is worth exploring.
   > - Don't offer again knowledge that didn't land; try another angle or another item. Build on what landed.
   > - Keep to the scope: don't make it sound like all of them when it is about one group or part of their life.
   > - The question, in "question": when the reply asks them something, write it in "text" with "when": "now" and, in "why", what Zeph needs it for. A question worth asking but not in this reply goes in with "when": "later" and, in "why", what it is for and why it waits; code keeps it queued. To ask a queued question now, give its number in "queued" (e.g. 2 for [Q2]). No question at all: null. Code marks a question asked only once the reply was sent.

2. Where it says to use the earlier plans so you don't ask again what was already answered, change it to: "Use them to see whether the last reply asked."
3. Under AVAILABLE CONTEXT, add "the \"Journey so far\" block," after the possible reason.
4. Under ANSWER FORMAT, add this line after `"asks_question"`: `"question": null | {"text": "<the question>", "when": "now" | "later", "why": "<what it is for, and why it waits>", "queued": <a queued question's number, or null>},`

**After the deploy:** check `docker compose logs backend | grep "Kept the stored"` names only `understand_stage_planner_prompt`, and that a Journey check call's input in the Model Call Log holds "Journey so far".

### 0193: the Journey Manager owns Journeys; Casual stays Casual (13 Dec 2026)

0193 reloads three prompts (journey-manager issue 06, ADR-0051) and adds a mark on each Direction record for a reply whose Stage Planner held its Journey back:

- `conversation_director_prompt`: the Director picks Casual or a Journey (`"direction": "journey"` and its number) and is told nothing about where a Journey is (no step, no "ready to share"). An answer naming the stage still works, so an edited prompt keeps working.
- `casual_planner_prompt`: a held Journey is shown by name only; a Casual reply does no Journey work and never tests whether a possible reason fits.
- `journey_judging_prompt`: the new Understand state names; Understand is judged only from their messages on Casual turns; Share is never reached at Conversation end; the Recognition points are gone.

Checked read-only on 13 Dec 2026 (14:20 SGT, Asia/Singapore): prod is at 0188 and all three stored prompts equal the old seed text, so 0193 reloads them. Nothing to merge by hand. If you edit one of them before deploying, it is kept and named in the log.

**After the deploy:** `docker compose logs backend | grep "Kept the stored"` should name none of these three.

### 0194: Knowledge versions hold examples and look-alike questions (13 Dec 2026)

0194 adds two empty list columns to `knowledge_versions`, `examples` and `look_alike_questions` (journey-manager issue 08, ADR-0051). It writes no rows and changes no prompt. Nothing to do by hand.

What changes after the deploy: approved items may carry the two fields (the pipeline writes them from issue 09; the planner reads them from issue 11). On an Understand Journey the planner now shows the Formulation's item at its **current** published version, also when the version the Formulation pins was retired (before, it showed nothing). A new item version that only adds examples or look-alike questions no longer makes Patterns waiting for knowledge get a Formulation call; one that changes the definition, indicators, applicability or mechanism still does.

### 0195: Moves for each Understand state (13 Dec 2026)

0195 (journey-manager issue 05, ADR-0051) gives each Understand state its own Moves and drops the "no two questions in a row" rule for Understand.

What it does by itself:

- Adds five Moves, last on the Moves page: **Observe, Synthesise, Explain, Challenge, Conclude**. Explain and Challenge have "Explains" ticked. All five have the new **"Journeys only"** tick, so a Casual reply never offers them. A Move you already have under one of those names (any case) is left as you wrote it and gets no tick: tick "Journeys only" on it yourself if Casual shouldn't use it, and "Explains" on an Explain or Challenge.
- Four new settings in Platform Settings, one per state: **Moves for Understand, Get context** (Get curious, Observe, Explain, Reframe), **Share** (Synthesise), **Explore it together** (Explain, Reframe, Challenge, Observe, Synthesise, Get curious) and **Aware** (Conclude). On a Journey, Get curious is how Zeph asks. The reply that sums up Aware leads with the first Move under Aware. The old "Moves for the Understand stage" setting is no longer read; its row stays, unused (prod's, checked read-only on 13 Dec 2026, is still the seed list, so no edit of yours is lost).
- The planner is no longer sent back for asking a question right after a reply that asked one.

**Hand-merge `understand_stage_planner_prompt`** (prod's is your own rewrite, so 0195 keeps it). Do it after the 0190 and 0192 steps above. Without it, the planner is still offered only its state's Moves (code does that), but it isn't told what the new Moves are for, still reads "never in two replies in a row", and never names a "topic". In Dashboard → Platform Settings → Understand Stage Planner prompt:

1. At the end of PURPOSE, add:

   > Go with the flow. Each reply starts from what they just said and picks the Move that fits it from the state's Moves, the way a friend who knows this field well would. There is no script and no rule that every reply must ask or must give. Most replies give them something back: an observation, an explanation, a reframe. A question is for what is genuinely missing.
   >
   > The target shape:
   > - They say: "I feel like I'm never good enough." Zeph: "What makes you feel that way?" (Get curious: Zeph knows nothing about it yet.)
   > - They say: "I always compare myself to others." Zeph: "I wonder if the problem isn't your performance, but the way you measure your worth. If someone else's success becomes your benchmark, even your own achievements might never feel sufficient." (Explain, from an item. No second question.)
   > - Then, once Zeph knows enough of the scope, it asks before sharing the possible reason.
   >
   > Another, about a group of friends who never reach out first. They say: "They listened, nothing changed." Good: a Reframe from the dichotomy of control: "Telling them was yours to do, and you did it. What they do with it is theirs." Bad: "Does it feel more like they don't care, or that they forget?" (an either/or built to test the theory). Bad: "Is it like that with your other friends too?" when they already said it is only this group.

2. Under JOURNEY STEPS, put each state's Moves after its name: "1. Get context (Get curious, Observe, Explain, Reframe)", "2. Share (Synthesise)", "3. Explore it together (Explain, Reframe, Challenge, Observe, Synthesise, Get curious)". Under Share, add: "A perspective from another item may come first, in the same Synthesise."
3. Add a new section after JOURNEY STEPS:

   > THE MOVES
   >
   > - Get curious is how Zeph asks: one open question about what is genuinely missing, like the scope (which group, which people, since when) or whether it is different with other people. Any answer fits it. Never ask what "Journey so far", the User Portrait or their Life Threads already say.
   > - Observe: say what you noticed, linking what they just said to what they said before, in their words.
   > - Synthesise: pull what they told you together into what it might add up to. At Share it carries the possible reason, after their yes.
   > - Explain: teach the "why" openly: why people may feel or act this way, from the item, and what it means for them. Name the idea or where it comes from only when they ask. Naming options that could fit (lower their expectations, talk to them, step back) is an Explain too: name two or three and push none. Choosing and trying one comes later, not on this Journey.
   > - Reframe: offer a different, honest angle on a belief or story that holds them back, from the item.
   > - Challenge (only once the possible reason was shared): question an assumption gently but directly, from the item.

4. Under PLANNING THE NEXT REPLY, change step 6 to: "6. Ask at most one question." (delete "and never in two replies in a row on this Journey: code checks it…" to the end of that step). In the 0192 line "Use them to see whether the last reply asked.", delete that sentence.
5. Under MOVES AND KNOWLEDGE, replace the line "When the reply says what an idea means for them, lead with \"Offer a perspective\" if it is one of the Moves you may make." with:

   > - What Zeph explains comes from these items, never from your own reasoning. Explain, Reframe and Challenge explain, and so does naming options: a plan that leads or supports with one must choose, by number in "knowledge", the item it is built on. Code sends a plan that explains with no item back to you.
   > - When no item shown fits but the reply should explain something, keep the Move, leave "knowledge" [] and name in "topic", in a few words, what the explanation is about; code may then give you one source to think with, for this reply only. Otherwise plan a reply that explains nothing, with Get curious or Observe. Never make up an explanation. If they asked for one and there is none, the reply says plainly it doesn't have a good answer to that yet.

6. Under AVAILABLE CONTEXT, change "available Moves" to "the state's Moves you may make".
7. Under ANSWER FORMAT, add this line after `"knowledge_claims"`: `"topic": "<what an explanation with no item is about, in a few words, or null>",`

Checked read-only on 13 Dec 2026 (SGT, Asia/Singapore): prod is at 0188, its Understand Stage Planner prompt is your own rewrite, and it has no Moves named Observe, Synthesise, Explain, Challenge or Conclude, so all five are added.

**After the deploy:** check `docker compose logs backend | grep "Kept the stored"` names only `understand_stage_planner_prompt`; the Moves page lists the five new Moves with "Journeys only" ticked; and an Understand Stage Planner call's input in the Model Call Log lists only its state's Moves under "Moves you may make".

### 0196: the Understand Stage Planner sees how to use each item (13 Dec 2026)

0196 (journey-manager issue 11, ADR-0051) changes no rows. Code now shows the Understand Stage Planner, for each item, "More about it" (the explanation), "Everyday signs" (indicators), "Its parts" (components) and, once an item has them, its worked examples and look-alike questions. Casual, Reflect and Act are unchanged, and the reply still gets only the planner's point and the "never say" lines.

**Hand-merge `understand_stage_planner_prompt`** (prod's is your own rewrite, so 0196 keeps it). Do it after the 0195 steps above. Without it, the planner still sees the new fields but isn't told what they are for. In Dashboard → Platform Settings → Understand Stage Planner prompt, under MOVES AND KNOWLEDGE:

1. Where it says what each item shows (what it is, when it fits, how it works…), add at the end: "more about it, its everyday signs and its parts, and, when it has them, worked examples and look-alike questions."
2. After the line "Choose an item only when its \"When it fits\" matches what they are going through…", add:

   > - Check their words against an item's everyday signs: what they actually said or did, not what you guess.
   > - When two ideas could fit what they said, don't run with one. When Get curious is one of the Moves you may make, first ask one of the item's look-alike questions, in their own words about their life and naming neither idea, and let their answer decide. Otherwise build on neither until it is clear.
   > - An item's examples show the shape of a Move with that idea: what a good reply does, and how a bad one fails. They are not words to copy, and their situations are not theirs: build the reply from what they just said.

**After the deploy:** `docker compose logs backend | grep "Kept the stored"` names `understand_stage_planner_prompt`; an Understand Stage Planner call's input in the Model Call Log shows "More about it:", "Everyday signs:" and "Its parts:" under each item.

### 0197: an Observe that interprets needs a knowledge item (13 Dec 2026)

0197 (journey-manager issue 07, grill Q15, ADR-0051) rewrites Observe's "how to do it" where it still reads as 0195 added it, and reloads the Understand Stage Planner prompt where no Admin edited it. The planner's answer now has `"interprets"`: true when the reply gives any reading of why they do or feel something, or of what it means. Code treats such a plan like one that explains: with no item it is sent back, then a gap note and web search, then the fallback. Observe stays the plain link ("you said X before, and now Y"). Found in the replay of your 11 Dec chat: Observe replies said "That sounds more like a rule you landed on than something you actually feel" with no item behind them.

**Hand-merge `understand_stage_planner_prompt`** (prod's is your own rewrite, so 0197 keeps it). Do it after the 0195 and 0196 steps above. Without it, the planner never sets `interprets`, so an interpreting Observe still goes out with no item. In Dashboard → Platform Settings → Understand Stage Planner prompt:

1. Under THE MOVES, change the Observe line to: "Observe: say what you noticed, linking what they just said to what they said before, in their words. Only the link ("you said X before, and now Y"): no reading of why or of what it means."
2. Under MOVES AND KNOWLEDGE, in the line "What Zeph explains comes from these items…", replace its last sentence ("Code sends a plan that explains with no item back to you.") with:

   > So does any reading of why they do or feel something, or of what it means ("sounds more like a rule you landed on than something you feel", "it looks like you stopped waiting on them", "might be how you protect it", a guess at what they feel underneath), whatever the Move, Observe included: set "interprets" true and choose its item. Code sends a plan that explains or interprets with no item back to you.

3. In the line "When no item shown fits but the reply should explain something…", change "Otherwise plan a reply that explains nothing, with Get curious or Observe." to "Otherwise plan a reply that explains nothing and reads nothing into their words, with Get curious or an Observe that only links ("interprets" false)."
4. Under ANSWER FORMAT, add after `"asks_question": true | false,`: `"interprets": true | false,` and, after the line explaining "asks_question", add: `"interprets": true when the reply gives any reading of why they do or feel something, or of what it means, in any Move; false when it only asks, acknowledges or links their words.`

If you edited the Observe Move on the Moves page after 0195, 0197 keeps your wording: add the same rule to its "How to do it" yourself ("Only the link: no reading of why, of what it means or of what they feel underneath. A reading explains, so it needs a knowledge item.").

**After the deploy:** `docker compose logs backend | grep "Kept the stored"` names `understand_stage_planner_prompt`; the Moves page shows Observe's new "How to do it"; an Understand Stage Plan in the Model Call Log has `"interprets"` in its answer.

### 0198: a reply to Zeph's Journey talk stays on the Journey (13 Dec 2026)

0198 (journey-manager issue 07, grill Q16, ADR-0051) reloads `conversation_director_prompt` where you never edited it. While on a Journey, the Director now names a `leave_reason` when it goes Casual (stop, not now, a no, leaving, something urgent, a strong new moment, a waiting Lead); code keeps the Journey when it names none, so "What do you mean?" after a Journey reply is answered on the Journey. The prompt also says Openings are only for starting or coming back to a Journey.

Prod's Director prompt is the plain seed (checked read-only today for 0193), so 0193 and then 0198 reload it. Nothing to merge by hand. If you edit it before deploying, it is kept: then add the "Staying on a Journey" lines and the `"leave_reason"` answer field from the seed yourself, or every Casual pick while on a Journey is kept on the Journey.

**After the deploy:** `docker compose logs backend | grep "Kept the stored"` doesn't name `conversation_director_prompt`; a Director call's answer in the Model Call Log has `"leave_reason"`.
