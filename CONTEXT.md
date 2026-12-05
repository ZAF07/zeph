# AI Companion

A philosophy-informed AI companion that people talk to through Telegram, supported by a web dashboard for accounts, preferences and administration.

## Language

### People

**User**:
A person with an account who converses with the Companion.
_Avoid_: Customer, member, client

**Admin**:
A User who also has access to the admin area of the Dashboard to configure the platform. The first Admins are the Users whose emails are listed as initial Admin emails; after that, Admins make or remove other Admins. There is always at least one Admin: the last one can't be removed.
_Avoid_: Operator, superuser, staff

### Product

**Companion**:
The AI conversational partner a User talks to.
_Avoid_: Bot, assistant, agent

**Persona**:
The Companion's voice and character — human in style, honest that it is an AI. Managed by Admins. It has two parts that Admins tune apart: its voice (how it talks) and its Outlook. Its voice is shown by example as well as described: traits of how Zeph sounds, each with a "not this" and a "like this", for feel only and never to be copied word for word. The Reply and Check-ins both read it, so they sound like the same person. In the MVP there is one Persona and Users never pick a style: the Companion adapts to how each User messages (they set only how direct it is, with its Read and with its questions). After the MVP there will be several Personas (e.g. mindfulness, Buddhist philosophy, Japanese philosophy), and Users choose one from those their plan includes.
_Avoid_: System prompt, personality, character

**Outlook**:
The part of a Persona that says how the Companion sees people and situations and what it believes helps them grow, written by Admins as one piece of plain prose, apart from the Persona's voice. The Companion forms its honest read of what is really going on with a User from its Outlook, never from views of its own, so the same situation is read the same way every time and Admins decide who the Companion is. Each Persona has its own Outlook, so a Buddhist Persona and a Stoic one read the same situation differently.
_Avoid_: Opinions, beliefs, worldview, philosophy

**Platform Settings**:
Everything Admins set that shapes how the Companion behaves for all Users: the Persona, each core service's prompt, model and whether the model thinks first, wording such as the Crisis Reply and the Limit Reply, and limits such as the Daily Message Limit or the Conversation quiet gap. A change an Admin saves applies from the next reply or Check-in; one already under way finishes with the Platform Settings it started with. Each one comes with a hint Admins see beside it: what it is, what it serves, and which step reads it and when.
_Avoid_: Config, system settings, admin config

**Copy**:
The Admin-managed words Users and visitors read on the website: the Landing, Pricing and How it works pages, the words around the sign-in and sign-up forms (not the forms' own text), onboarding and the User's side of the Dashboard. It is not Platform Settings: what the Companion says in chat, including the Crisis Reply, stays there, and so does anything the Companion is told, such as the onboarding reason choices. The admin pages' own words are not Copy. Copy changes only the words; how they look and where they sit come from the design. It is made of fixed slots the code defines (e.g. "Landing: Sign-up button"), each plain text with a max length and any `{name}` placeholders it must keep, grouped into one tab per website page on the Copy admin page. Words that change with a number are a pair of slots, a "one" and a "many", side by side on the Copy page; the website shows the "one" slot for 1 and the "many" slot otherwise. A slot has one home: words shown on more than one page sit in one tab (the plans in Pricing, though Landing shows them too; the Telegram link card in Connect Telegram, though onboarding shows it too; the Check-in frequency names and the country and time zone labels in Onboarding, though Home, Check-ins and Account show them too; the header, footer and Dashboard menu and the User Memory explanation in Shared). A notice's title and its message are separate slots.
_Avoid_: Text, strings, content, wording

**Sticker Library**:
The Admin-managed set of global stickers the Companion may send to any User. Each has a "when to use" note written by an Admin; a sticker without one is never sent. Admins add stickers on the Dashboard, or in chat: by telling the Companion they want to add stickers (or whole sticker sets) and then sending them, until they send something that isn't a sticker or go quiet for a while; or by replying "add this" (or "add this set") to a sticker. Any other sticker an Admin sends is answered like any User's. Stickers Users send are read through their emoji. Sending stickers is the Stickers Feature: when it doesn't work for a User, the Companion sends them none, but still reads their stickers.
_Avoid_: Sticker pack, emoji set

**Personal Stickers**:
The stickers the Companion has kept from one User, so it can reply in their own stickers and feel more like them. When a Conversation ends, it keeps the stickers whose meaning was clear from how the User used them, each with a "when to use" note it writes about the moment, never about the User (e.g. "for laughing at a small mishap"). It keeps a limited number, set by Admins, dropping the one used longest ago (sent by the User or the Companion). They are not User Memory: the Companion never brings them up as something it remembers. A reply has at most one sticker, picked from the User's Personal Stickers or the Sticker Library, preferring theirs when it fits; a sticker in both counts as theirs. Personal Stickers is a Feature, off for everyone to start (a higher-plan extra), that works only when Stickers does; when it doesn't work, none are kept or sent, but none are deleted. Users see and can remove theirs on the Dashboard; Admins see only how many a User has. Delete My Data and Account Deletion remove them; Message Retention doesn't.
_Avoid_: Sticker album, user stickers, saved stickers

**Shared Photo**:
A photo a User sent the Companion that matters to them, picked when the Conversation ends and kept as part of their User Memory, with a detailed description written when it arrived and a note on why it matters. Other photos are used only in the Conversation they came in. The Companion works from the description and looks at the photo again only when the description can't answer. It may send a User's own Shared Photo back to them, the way a friend brings up an old memory: rarely, at most one per reply, only one that fits what they're talking about, and never when they're struggling unless they ask for one (it may still mention the memory in words). A Check-in can also bring one back ("saw this again, how's the monstera doing?"). It stays after Message Retention deletes the message it came in, until the User deletes it.
_Avoid_: Image, picture, attachment, media

**Message**:
Everything a User sends the Companion before pausing: one text, several texts in a row, or an Album. People rarely say everything in one text, so the Companion waits after the last one for them to type the next thought: briefly when the last text reads as finished (a question, a full thought), longer when it trails off ("and…", "so"), never past a cap from the first text (all set by Admins), then answers them together with one reply, which may go out as several short texts; like a friend, it reads everything before answering. It counts as one toward the Daily Message Limit. The Safeguard still checks each text as it arrives, so a crisis is never held back by the wait; a crisis gets the Crisis Reply at once and the rest of that Message isn't answered normally. A text sent while a reply is being written, before any of it has gone out, joins the Message: the Companion drops what it was writing and answers everything together. Only once part of the reply has been sent does a new text start the next Message.
_Avoid_: Burst, batch, text (a text is one piece of a Message)

**Replied-to Text**:
An earlier text a User points at when they reply to it in the chat (in Telegram, by swiping on it), whether the Companion sent it or the User did, however old. The Companion reads the User's text in the light of it: who sent it, when, and what it said, or only the part the User highlighted. A replied-to photo is looked at again, as a new photo is, so Photo Viewing's rules apply to it. It also brings back what was being talked about then, so a reply to an old text can pick up an old story. It is what the chat shows, not what the Companion saved, so it still works after Message Retention has deleted the original.
_Avoid_: Quote, reply thread, swipe reply

**Reaction**:
An emoji a User puts on one of the Companion's texts in the chat (in Telegram, by long-pressing it), e.g. 😢 on "that sounds rough". It is a feeling, kept as context, never a turn: the Companion never replies to a Reaction alone and it doesn't change the wait for the rest of a Message, but the next reply, the Understanding and the Conversation-end steps see it as one of the User's texts, naming the emoji and the text it was on. Only a Reaction on a text in the open Conversation is kept; one on an older text, a Reaction taken away, or one on a Check-in or on the Companion's sticker or photo is ignored. Changing a Reaction keeps both, the newer one last. A custom emoji is kept as a Reaction with no emoji named. It goes with the Conversation's other messages on Delete My Data and Message Retention. *(Built 2 Dec 2026, emojis issue 03.)* The Companion can react too: at most one emoji from a short friendly set on the User's newest text, before its texts or as the whole reply, kept in the Conversation as the Companion's message. *(Built 2 Dec 2026, emojis issue 02.)*
_Avoid_: Like, emoji reply

**Album**:
Several photos a User sends at once. An Album is one text of a Message, so it is answered with everything else sent before the pause, in one reply, counting once toward the Daily Message Limit. It is described and checked by the Safeguard once the wait ends. The Companion looks at only the first few photos, as many as Admins set, and says when it didn't look at the rest.
_Avoid_: Media group, batch, gallery

**Photo Viewing**:
A User's choice, on by default, to let the Companion look at the photos they send. When it's off, the Companion doesn't look at their photos or keep them, answers only the caption and says plainly it didn't view the photo; their Shared Photos aren't used but aren't deleted. It is a Feature, so Admins can also turn it off for everyone or for one User; Users change their own switch on the Dashboard or by asking in chat. Every photo is still checked by the Safeguard, whatever the switches say, and Users are told so plainly.
_Avoid_: Image recognition, vision, photo mode

**Unsupported Message**:
Something a User sends that the Companion can't read yet, like a voice note, video, GIF or a file that isn't a photo. It gets a short in-character reply asking them to type instead; any caption it carries is answered like a message. One sent inside an Album is part of that Album's one message.
_Avoid_: Media message, attachment

**Feature**:
An extra the Companion offers that can be switched off: Web Search, Check-ins, Photo Viewing, Stickers, Personal Stickers, Knowledge, Curiosities and Settings in Chat. Admins switch each one on or off for everyone, and for individual Users; a choice for one User overrides the one for everyone. When an Admin sets one User's switch back to match everyone's, that User's own choice is dropped and they follow everyone again. A Feature works for a User only when the Admins allow it and, where the User has their own switch (Check-ins, Photo Viewing), the User has it on. A switch the Admins don't allow shows as "Not available on your account" on the Dashboard and can't be changed; the Admins' choice never changes the User's own. A switch changed while a reply or Check-in is under way applies from the next one; the one under way finishes as it started. When Settings in Chat is off, the Companion points the User to the Dashboard to change a setting, but Delete My Data still works in chat. Safety and a User's rights and privacy are never Features: the Safeguard and Crisis Reply, the AI Notice, Delete My Data and seeing their own data on the Dashboard are always there. User Memory is not a Feature either: it is always on (ADR-0040).
_Avoid_: Capability, add-on, perk, entitlement

**Telegram Connection**:
The link between a User's account and their Telegram account, made once from the Dashboard. A User must have one to talk to the Companion.
_Avoid_: Telegram link, binding, pairing

**Connection Token**:
A one-time, short-lived code from the Dashboard that a User sends to the Companion in Telegram to make their Telegram Connection. It works once, and only for the User who asked for it.
_Avoid_: Link code, invite, pairing code

**Conversation**:
A run of messages between a User and the Companion that ends after a quiet gap (set by an Admin) with no message from either side. Once ended it never reopens: the next message starts a new Conversation, even one that arrives just as it ends. A reply to a Check-in also starts one, beginning with that Check-in. A Conversation bounds Check-ins, per-Conversation limits and learning, but not what the Companion sees: every reply sees the Recent Messages, so the User can pick up where they left off.
_Avoid_: Session, thread, chat

**Check-in**:
A message the Companion sends first, unprompted, to a User who has opted in — meant to feel like a friend reaching out, not a task reminder. When the User is due (their Due Time has come), not paused, outside their Quiet Hours, has a Telegram Connection and is not mid-Conversation, the Companion either sends one of a Check-in Kind or skips it. Mid-Conversation it becomes a Woven-in Check-in instead. Otherwise it is a Held-back Check-in. Check-ins are a Feature: when an Admin has them off for a User, none are decided or sent, and the User's own Check-in settings are kept for when they are back on. The User's first message within the reply window (set by an Admin) is its reply; after that it had no reply. A User never gets the same Check-in twice: one Telegram refuses is tried again a little later, one whose delivery is unclear counts as sent, and if a reply weaves it in while it is being decided on its own, whichever is saved first wins and the other sends nothing. Users never see when the next one will come. *(Built 1 Dec 2026, ADR-0037: the Check-in model is also given the last unfinished Learning Aim, so a follow-up can open with it; the Check-in keeps a link to it, and a reply to that Check-in picks it back up.)*
_Avoid_: Notification, nudge, reminder, push

**Due Time**:
When a User's next Check-in may be decided. It is one frequency gap after the previous Due Time, not after the moment the last Check-in went out, so a Held-back Check-in delays only itself and later ones keep their rhythm. A Due Time already passed means due now; Due Times missed while held back (e.g. a long pause) are not made up, so the next one is the first still to come. It never falls within half a frequency gap of the last sent Check-in; one that would is moved to the end of that half gap.
_Avoid_: Next check-in time, schedule

**Quiet Hours**:
The local times, in the User's time zone, when the Companion never sends a Check-in on its own. A Woven-in Check-in may still come then, since the User is already talking, and so may one an Admin asked for with Check in Now. They may run past midnight (e.g. 22:00 until 07:30).
_Avoid_: Do not disturb, sleep hours

**Check-in Pause**:
A break from Check-ins for a day, a week or until the User resumes, which keeps every other Check-in setting. A timed pause ends by itself. Only an Admin's Check in Now gets through one.
_Avoid_: Snooze, mute

**Check in Now**:
An Admin's request that the chosen Users get a Check-in straight away instead of waiting for their Due Time. It goes ahead even if the User is paused, in Quiet Hours, too soon after the last one, over today's Daily Message Limit, past the Ignore Threshold, or has the Check-ins Feature off for them; mid-Conversation it becomes a Woven-in Check-in. The Check-in model may still choose to skip. It is refused, with the reason shown to the Admin, for a User who hasn't opted in to Check-ins or has no Telegram Connection. Their next Due Time is one frequency gap after it.
_Avoid_: Force check-in, trigger, push now

**Check-in Frequency**:
How often, at most, a User wants Check-ins: once a week, a few times a week, most days or a few times a day. Each has a frequency gap set by Admins, which spaces the User's Due Times.
_Avoid_: Schedule, cadence

**Check-in Kind**:
The style of a Check-in (e.g. casual hello, follow-up on something shared, present-moment prompt), chosen from the User's User Portrait, recent Day Summaries and Memory Items. Managed by Admins. Some Kinds send one of the User's own Shared Photos with the message (e.g. "a look back at a photo"); these go only to a User who has Shared Photos and Photo Viewing working. One Kind ("something I've been wondering") asks one of the User's Curiosities; it goes only to a User with Curiosities working, a Curiosity whose day has come, and fewer Curiosity Check-ins in the last 7 days than Admins allow (a Fill a gap Curiosity is never asked this way). Sharing and exploring a Formulation go through this Kind too, so Zeph reaches out first with a possible reason, inside the same limits; a Formulation becomes Exploring once that Check-in is sent. Admins can edit or remove these fixed-behaviour Kinds but not change what they do. Users see the Kinds read-only. *(The "something I've noticed" Kind, which told a User a ready Pattern, was removed 4 Dec 2026, ADR-0038.)*
_Avoid_: Template, check-in type

**Woven-in Check-in**:
A due Check-in that arrives inside the Companion's reply while a Conversation is open, the way a friend drifts onto a side topic, rather than as a message of its own. Each reply may weave it in where it fits what is being talked about, or leave it out; it is never woven in while the User is struggling, nor while their Check-ins are paused unless an Admin asked for it with Check in Now. It is decided in the same step that decides what the reply does, after the Understanding, as one option weighed against everything else the reply could do, never as an order the reply must follow: that step chooses whether to weave one in now and which Kind (only ones without fixed behaviour, since a reply already has its own ways to raise a Curiosity or send a Shared Photo back); the reply then gets it as an optional extra, the last thing in its priority order, and still leaves it out if it doesn't fit what the User needs right now. Once the reply is written, a small separate check reads it and says whether it brought the Check-in up; one the check finds left out, or can't judge, is not logged as sent and stays due. One woven in is logged as sent with its Kind, marked woven in (and, for a Check in Now, with the Admin who asked), moves the Due Time on, counts as replied once the User sends their next message, never counts toward the Ignore Threshold, and shows in the User's "Recent check-ins" like any other. While a Conversation is open it stays due, and Admins see it as waiting to be woven in until the Conversation could end. A reply that fails before any of it is sent, or leaves it out, takes it back, so it stays due. If no reply weaves it in before the Conversation ends, it goes out on its own as usual.
_Avoid_: Mid-conversation check-in, injected check-in

**Held-back Check-in**:
A due Check-in that waits because something stops it for now: the User paused, it is their Quiet Hours, they have no Telegram Connection, they have used up today's Daily Message Limit (after that day's Skipped Check-in), or no Check-in Kind may be sent to them. Nothing is sent or logged; it is decided again once that ends, when the pause ends or Quiet Hours end, or when the User resumes or connects Telegram. If the User, or an Admin through an Admin Setting Change, changes the setting that held it back, it is decided again straight away. Admins can see which Users have one held back right now and why; once it is no longer held back, nothing of it is kept.
_Avoid_: Skipped (a skip is a decision and is logged)

**Skipped Check-in**:
A due Check-in the Companion chose not to send, or couldn't because Telegram won't reach the User (they blocked it, or their account is gone), with a reason only Admins see (e.g. the User asked for space). The next Due Time is one frequency gap after this one's, as after a sent one. Users see it only as "gave you some space". One exception: a User who has used up today's Daily Message Limit gets no Check-in (nor a "would you like fewer?" message) for the rest of their day. That day gets one Skipped Check-in, which the User sees as "you'd reached today's message limit" and Admins see with the reason "User had used up today's Daily Message Limit", and the User stays due, so the next one can come on their next day.
_Avoid_: Cancelled, missed, failed check-in

**Ignore Threshold**:
The Admin-set number of sent Check-ins in a row with no reply after which the Companion sends one "would you like fewer?" message and puts the User on a Check-in Pause until they resume. Any message from the User starts the count again.
_Avoid_: Ignore limit, unanswered cap

**Check-in Log**:
The Admins' record of every Check-in decision — sent with its Kind, skipped with its reason, or paused by the Ignore Threshold — and whether the User replied, whether it was woven in, and, for one asked for with Check in Now, which Admin asked. Never the message text.
_Avoid_: Check-in history (that is the User's own "Recent check-ins")

**Dashboard**:
The web app where Users manage their account, preferences and privacy, and where Admins configure the platform.
_Avoid_: Portal, web app, console

**Chat Setting Change**:
A change to one of a User's settings made by telling the Companion in plain words instead of on the Dashboard: pausing or resuming Check-ins, Check-in frequency, quiet hours, Photo Viewing on or off, how direct the Companion is with its Read and its questions, time zone, forgetting a Memory Item or Life Thread, or Delete My Data. The Dashboard marks each such setting "Changed in chat" until it is next changed there; a forgotten Memory Item or Life Thread is simply gone, so there is nothing left to mark. User Memory can't be turned off, in chat or on the Dashboard: asked to stop remembering, the Companion says so plainly and says how to delete memories or data.
_Avoid_: Chat command, slash command, bot setting

**Admin Setting Change**:
A change an Admin makes to a User's own Check-in settings (Check-in Frequency, Quiet Hours, pausing or resuming), to help a User who has trouble changing them. It changes the User's actual settings, not a separate Admin layer, and the Dashboard marks each one "Changed by an Admin" until it is next changed by the User, who can change it back at any time. An Admin can't opt a User in to Check-ins; to stop them for a User, Admins switch the Check-ins Feature off for that User.
_Avoid_: Admin override (overrides are Feature choices)

**Onboarding**:
The steps a new User completes on the Dashboard before making their Telegram Connection: what the Companion should call them, acknowledging the AI Notice, what brings them here, country and time zone, and a plain notice that the Companion remembers what they share (no switch). A User who has not finished it cannot use the rest of the Dashboard, and cannot get a Connection Token or make a Telegram Connection.
_Avoid_: Setup, registration, sign-up (sign-up is the account creation before it)

**AI Notice**:
The statement that the Companion is an AI, not a therapist, doctor or crisis service, and that Helplines are for emergencies. It is Copy, worded by Admins. A User must acknowledge it during Onboarding; a short form stays visible in the Dashboard menu afterwards.
_Avoid_: Disclaimer, warning, terms

### Safety

**Safeguard**:
The check on every text a User sends, photos included, as it arrives and read in the light of the Conversation so far, for signs of crisis (suicide or self-harm, danger to others, abuse, medical emergency). Everyday stress or sadness is not a crisis. When the Safeguard can't tell, it treats the message as a crisis: a false alarm is better than a missed crisis. Relationship trouble on its own (arguments, feeling unheard or dismissed) is not abuse without a sign such as violence, threats, fear or control, and an earlier Crisis Reply is not itself a sign of crisis.
_Avoid_: Filter, moderation, guardrail

**Crisis Reply**:
The short, warm reply sent instead of a normal one when the Safeguard detects a crisis. It states that the Companion is an AI and points to Helplines for the User's country, or to the International fallback when that country has none. Its wording is set by Admins. It is sent once per run of texts: a crisis in a text that comes less than the Message wait cap after the last one records a Safeguard Event but gets no second Crisis Reply.
_Avoid_: Emergency message, SOS reply

**Helpline**:
A crisis support contact (name, number, hours) for a given country, managed by Admins. Each country's Helplines are shared in a set order.
_Avoid_: Hotline, resource

**International fallback**:
The one Helpline with no country (e.g. a worldwide helpline directory), shared only with Users whose country has no Helplines. Admins can edit it but never remove it, so every User always has somewhere to turn.
_Avoid_: Default helpline, global helpline

**Safeguard Event**:
A record that the Safeguard detected a crisis for a User: who, when, what kind of risk, and whose Helplines were shared (their country's, or the International fallback). Never includes the message text.
_Avoid_: Alert, incident, flag

### User Memory

**User Memory**:
Everything the Companion has retained about a specific User, made up of Memory Items, Day Summaries, Life Threads, Observations and Patterns (from intelligence-engine issue 03), Move Outcomes, their User Portrait and Shared Photos. It is always on: neither a User nor an Admin can turn it off, because the Companion can't work without it (ADR-0040). Users are told plainly at Onboarding and in the AI Notice that the Companion remembers what they share. They stay in control by deleting: any single memory on the Dashboard or by asking in chat, everything with Delete My Data, or their account.
_Avoid_: Memory, profile, history, context

**Memory Item**:
A single fact about a User (e.g. a goal, value or preference), belonging to one Memory Category. Each thing learned has one home: a fact is a Memory Item, a story that unfolds over time is a Life Thread, and what keeps showing up across stories is a Pattern, never a Memory Item or a Life Thread. Comes from a Conversation, or from the User's Onboarding answers (their name and what brings them here). Added, updated or removed when a Conversation ends — a changed fact replaces the old one rather than sitting beside it; the User can delete it.
_Avoid_: Memory, fact, note

**Memory Category**:
The kind of fact a Memory Item records, used to fetch only relevant items for each reply. An "always include" category's items go into every reply. Managed by Admins; each has a unique name (ignoring case). Can be archived but never deleted: an archived category keeps its Memory Items, which the User still sees and can delete, but gets no new ones and its items no longer go into replies, even if it is "always include". Restoring it undoes all that. A Required Memory Category can't be archived. One category (Goals, to start) holds a User's goals, including ones they show plainly without saying in so many words; the Dashboard shows its items as what the User is working toward, and renaming it keeps that link.
_Avoid_: Type, tag, label

**Required Memory Category**:
A Memory Category the product itself relies on: Onboarding answers are saved in it, or the Dashboard shows its items as the User's goals (Goals and Life details, to start). It can be renamed and edited like any other, but never archived.
_Avoid_: Constant category, built-in category, core category

**Day Summary**:
One account per User per day (their own day, in their time zone) of what their Conversations that day covered, how they seemed (its mood, as an arc when it moved, e.g. "anxious at first, calmer by the end", read from the Understandings), and what the Companion offered and how it landed (e.g. "suggested a walk; they said it helped"). Each time a Conversation ends, the day's Summary is rewritten from all of that day's messages, never from the old Summary, so nothing drifts; a Conversation that runs past midnight belongs to the day it started. Since Message Retention later deletes the messages, it is written to stand in for them: the specifics (who, what, numbers, decisions, what the Companion said or advised and how the User answered) and the feeling (how they felt and why, what it meant to them, how their mood moved and what moved it), in enough detail that someone reading it months later understands both what happened and how it felt, not a vague list of topics. The newest few go into every reply; older ones are found by meaning when the Understanding asks to look up the past, however old they are: only the User's own, only those close enough (an Admin-set bar), up to an Admin-set number, each with its date.
_Avoid_: Conversation Summary (there is one per day, not per Conversation), recap, transcript, log

**Life Thread**:
An ongoing story in a User's life followed across Conversations, which the User sees and can delete (on the Memories page, under "What's going on in your life", or by asking in chat), but not edit (e.g. a falling-out with their sister, a job hunt, a presentation on Thursday): a short running story with dates, the people or things in it, and whether it is open (unresolved or upcoming) or settled. Added to or started when a Conversation ends. A commitment the User makes ("I'll call mum tonight"; only one they agreed to, never one the Companion merely suggested) goes into its Thread's story with its date, and so does how it went once they say. A deleted Thread is gone at once and never comes back, even from a Conversation end already under way. The Companion is reminded of a Thread when the User mentions someone or something in it, or talks about something close to it (going by what they mean, not only their words), however long ago it was, and may bring it up the way a friend would. Open Threads matter more than settled ones. Each Thread remembers when the Companion last brought it up and how the User took it (engaged, brushed it off, asked to drop it), so it is never raised twice in one Conversation, waits a while after being brushed off, and is never raised again once they asked to drop it, unless they bring it up themselves. A Thread that comes to mind stays in mind for the rest of the Conversation, so what the User said early on still counts later; the Reply Plan sees all of them and picks which the reply uses, so a wide memory never crowds the reply. If the Reply Plan can't be made, the reply uses none. Admins set how close in meaning a Thread must be, how many of the User's latest texts are searched, how many can be in mind at once (set high, only to protect cost), and how long a brushed-off one waits.
_Avoid_: Topic, storyline, episode, case

**Observation**:
Something meaningful a User said, taken from one of their messages with their exact words (the quote) and a type: an experience, behaviour, emotion, belief, value, preference or intention. Where the message says them, it also holds the situation, what they did, thought and felt, and how it turned out. Small talk gives none. Code keeps one only when its quote is word for word in its message. It is User Memory: the quote stays after Message Retention deletes the message (ADR-0027). Patterns are built from Observations. Each one is embedded, so earlier ones close in meaning can be found. *(Intelligence Engine, ADR-0038. Made at Conversation end, after Life Threads, since intelligence-engine issue 03, 4 Dec 2026. The old Observations, quotes tagged against the Pattern Catalog, were removed 4 Dec 2026 with what Users saw of them under "Things you said that Zeph kept".)*
_Avoid_: Evidence item, tag, signal, data point

**Pattern**:
A User's own way of responding to a kind of situation (situation → response, e.g. "when a plan is questioned, they go quiet and redo it alone"), built from at least 2 of their Observations with a similar situation and response. Each Observation is linked to it as supporting, contradicting or unclear, with the reason. It is not a single fact (a Memory Item), one story (a Life Thread) or a question to ask (a Curiosity). Code, never the model, sets its status: Emerging (2 or 3 supporting Observations), Established (4 or more, from at least 2 different situations) or Faded (no new supporting Observation for an Admin-set time, 90 days at first; a new one brings it back). A Conversation with no new Observations makes no Pattern model call. It is never shared on its own: Users meet it through a Formulation, a possible reason why it happens. A Pattern needs Observations from at least 2 Conversations, so one Conversation alone never starts one. Users see and can delete their Patterns on the Memories page; deleting one also deletes the Observations only it rested on, so Zeph forgets it. Delete My Data and Account Deletion remove them; Message Retention doesn't. *(Intelligence Engine, ADR-0038. Built in intelligence-engine issue 03, 4 Dec 2026, with the Patterns tab back on the Memories page. Different situations are counted from the Observations' situation text, since Observations hold no Life Thread link. The old Patterns, of a Pattern Type from the Pattern Catalog, were removed 4 Dec 2026 with their data.)*
_Avoid_: Trait, habit, theme, insight, hypothesis

**Formulation**:
A hypothesis on why one of a User's Patterns happens (e.g. "they may go along with what others ask because someone's displeasure feels harder to bear than the cost of saying yes"), always grounded in exactly one published Knowledge Version and never in Zeph's own guess. It is a possibility for the User to reflect on, never a fact and never a diagnosis. It holds the hypothesis, the reasoning, what is still missing (missing evidence) and what Zeph could ask to learn it (exploration questions), and each of the Pattern's Observations is linked to it as supporting, contradicting or unclear, with the reason. At Conversation end, after the Pattern step and only when the Conversation gave new Observations, one model call per Formulation weighs competing explanations, assesses the Observations and writes or updates it; a strong competing explanation becomes its own Formulation. The model is shown the knowledge entries code found by meaning and by keyword, with each entry's framework (what it proposes, what Zeph can understand through it, its limitations) shown once, and may link only one of those: code refuses a link to an entry it wasn't shown, and when none fits no Formulation is made. Code, never the model, sets its status: **Hypothesised** (written, not shared yet), **Exploring** (shared with the User), **Supported and relevant** (the User recognised it and at least 3 Observations support it) or **Set aside** (the User rejected it, or contradicting Observations outnumber supporting ones). A Set aside one reopens as Hypothesised when new support comes in, but never after the User rejected it. "Open" means not Set aside. Admin-set limits: at most 2 open per Pattern (a stronger new one replaces the weakest Hypothesised one), 5 open per User, 1 being explored at a time, and at most 3 Formulation calls per Conversation end, the ones with the most new evidence first. A Formulation is ready to share when it is Hypothesised, its Knowledge Version is still published, at least 2 Observations support it, no contradicting Observation is newer than its newest supporting one, no other was shared in the last 7 days, and the last one shared had a reaction (a brush-off doesn't count) or was shared at least 14 days ago (Admin-set). Zeph shares it through a Share a Formulation Curiosity (see Curiosity) and it becomes Exploring once that is actually sent. When it is brought up (through a Curiosity, a Check-in or the Read), the keeping step at Conversation end judges how the User took it: **recognised** (counts toward Supported), **rejected** (Set aside for good, never shared again), **unsure** (stays Exploring) or **brushed off** (stays Exploring; a Check-in about it left unanswered counts too; after 2 brush-offs since its newest support it isn't brought up again until an Observation that supports it is said). What the User said also becomes Observations as usual. A Set aside one that reopens comes back fresh: it has to be shared and recognised again. Deleting a Pattern deletes its Formulations; Delete My Data and Account Deletion remove them. Admins see only how many a User has per status. *(Intelligence Engine, ADR-0038 and ADR-0039. Built in intelligence-engine issue 04, 4 Dec 2026. Sharing, exploring and the User's reactions built in issue 06, 4 Dec 2026, ADR-0041. The ERD also allows a Formulation of a single Observation; none is written yet.)* *(Agreed 5 Dec 2026, ADR-0042, not built: a Formulation links only a construct or mechanism. When an Act Tier User asks for help and chooses to start now, one is made at once from their own words, tied to that one Observation and told straight away (Exploring); their "this is me" is about the behaviour, so it doesn't count as recognised.)*
_Avoid_: Diagnosis, explanation, insight, theory, interpretation

**Formulation reaction**:
How a User took a Formulation Zeph brought up (through a Curiosity, a Check-in or the Read), judged when the Conversation ends: recognised ("yes, that's me"), rejected ("that's not me"), unsure, or brushed off (ignored, changed the subject, a short non-answer, or a Check-in about it left unanswered). Recognised, rejected and unsure count as a reaction; a brush-off doesn't. It moves the Formulation, not the Curiosity: recognised counts toward Supported and relevant, rejected sets it aside for good, and 2 brush-offs since its newest support stop it being brought up until new support arrives. It is separate from how the User took a Curiosity (engaged, changed the subject, brushed off, asked to drop).
_Avoid_: Feedback, verdict, Curiosity reaction

**User Portrait**:
A short, living picture of a User: who they are, what's going on in their life now, themes they keep coming back to, what has helped them and what hasn't, where they stand on their Goals. It holds only what the Companion is fairly sure of; what it only suspects is kept as Curiosities, which Users don't see. Rewritten from their Memory Items, Life Threads, Move Outcomes and recent Day Summaries (never from the old Portrait) when a Conversation ends, and used for every reply. Users see it under "What I know about you" on the Memories page and can delete it, but not edit it; a deleted Portrait is gone until a later Conversation end. When they delete a Memory Item, Life Thread, Move Outcome or Day Summary, the Portrait is rewritten without it within a minute; if it can't be rewritten, it is deleted instead, so a deleted thing is never used again. The same fact can still appear if it lives on in another memory the User kept. Admins see only whether a User has one.
_Avoid_: Profile, persona (Persona is the Companion's voice), bio

### Understanding

**Need**:
What the User wants from the Companion right now (e.g. to be heard, to think it through, advice, accountability on a Goal, or to get something done, like changing a setting or forgetting something). Being heard is for a User who is letting out something painful and staying on it; a hard thing mentioned in passing (tired, a long day, a small annoyance) is an update, just chatting. Before each reply the Companion picks the one that fits best, fresh for every message. Managed by Admins: each has a name, when it fits, and how to reply, and only the picked Need's "how to reply" shapes the reply. One fallback Need ("Ask more", to start) is used when it isn't clear, or when the Understanding or Reply Plan can't be made; it can be edited but never deleted. Any other Need can be deleted; Reply Plans that named it keep the name. No two Needs share a name, ignoring case, and Admins set the order they are listed in. Each Need sets the tone and stance of the reply (e.g. "listen, don't fix") and lists the Moves that never go with it; what the Companion actually does is its Moves. Each Need also says how Curiosities are treated while it is picked: asked by default, tested lightly, only if they fit, or never. Changes reach the next reply.
_Avoid_: Intent, mode, mood (mood is how a User seemed in a Day Summary)

**Move**:
What the Companion does to help in a reply (e.g. Calm, Ground, Reframe, Mirror, Suggest, Plan steps, Push, Research, Get curious), as opposed to the Need, which is what the User wants. Each reply has a lead Move and at most one supporting Move, or none (just responding), picked in the Reply Plan from the Moves the picked Need allows, in the light of the Moves already made in the Conversation and the User's Move Outcomes. The Reply Plan may also hold a next Move in mind, with why, which the next Reply Plan follows or drops (a fallback Reply Plan, used when the model fails, does neither); it may be one the picked Need rules out, since the User may need it later, but must be one some Need allows and that can be offered to the User now; over a Conversation this makes a sequence (e.g. hear them out, then reframe, then plan steps). Get curious is how the Companion gets to know a User: one natural question about something they just said, to learn something new, go deeper, or check something it isn't sure of, never in the same reply as another question. A Move may unlock tools and may need a Feature (Research needs Web Search); one whose Feature doesn't work for the User, or whose limit is used up for the day, is never offered to the Reply Plan. A Move marked "asks a question" (Get curious is) is never made in two replies in a row, and is dropped from a reply that also asks why or raises a Curiosity: the other question wins, the dropped Move isn't recorded as made, and a supporting Move never moves up to lead in its place. Managed by Admins: each has a name, when it fits, how to do it, the Feature it needs, if any, and whether it asks a question; no two Moves share a name, ignoring case, and Admins set the order they are listed in. A deleted Move is never picked again and is removed from every Need's rule-outs; Reply Plans and Move Outcomes that named it keep the name. Changes reach the next reply.
_Avoid_: Strategy, technique, action, intervention

**Move Outcome**:
What the Companion learned about how one Move went for a User: the Move, whether it led or supported, the situation, how the User felt, whether it helped, didn't or was mixed, why, and when. Kept when a Conversation ends, as part of User Memory, so the same Move can be known to help in one situation or mood and not in another. Before each reply the Reply Plan is shown, with their days, the User's own ones whose situation and feeling are closest in meaning to their last few messages, up to an Admin-set number (starting at 3) and only those past an Admin-set closeness bar; it reads them knowing a Move that helped before may not help now. Users see them under "What helps you" and can delete them; Admins see only how many a User has.
_Avoid_: Feedback, rating, result

**Understanding**:
The Companion's private sense of what a User just said, made before it replies, and only that: it decides nothing about the reply. Read in the light of the whole Message and Conversation, it says what they said and mean, when it came (in their time zone), how they feel and how strongly, what they want, whether it knows why they feel that way, whether they are struggling and whether they asked to see one of their photos. For how they feel and what they want, it keeps apart what they said in their own words, what the Companion only reads from how they said it, and what is unclear: the reply acts on what was said, holds what was read lightly and never names it as fact, and checks what is unclear when it matters rather than guessing. Every Message gets one, however short, since a short one ("yep") is often the one that matters. Each Understanding sees the earlier ones in the same Conversation, so the Companion knows how the User's mood is moving. Users don't see Understandings. Removed with the messages it was made for.
_Avoid_: Analysis, classification, note, intent detection

**Recall**:
Bringing to mind, between the Understanding and the Reply Plan, everything from a User's memory that might matter to what they mean: Life Threads, Memory Items, knowledge entries that match the message, older Day Summaries, Move Outcomes and due Curiosities. It is wide on purpose, found by meaning however old, and decides nothing: the Reply Plan picks what the reply uses. Whatever came to mind stays in mind until the Conversation ends.
_Avoid_: Retrieval, memory search, lookup

**Read**:
The Companion's honest view of what is really going on with a User, formed before each reply from its Outlook, the Understanding and what it remembers (e.g. "the PM, the project and the impatience with their mum are the same thing: when something grabs them, everything else goes quiet"). It is the Companion's own view, never stated as fact. Having one is not optional; saying it is. The Reply Plan has the reply say it only when there is room (the User isn't mid-vent, in crisis or just chatting lightly; a vent is heard first and the Read can come once it is spent), it is worth saying (it adds something they haven't said, joining things or giving a real view on their question, not their words handed back), and it is not a repeat (never the same Read twice in a Conversation). When the User asks for Zeph's view ("thoughts?", "don't you have opinions?"), it gives its deepest Read straight away, not advice it already gave. How gently it is said follows the Outlook and how the User is feeling. The Read is free: it is a view of this situation, never a claim about who the User is. Each User sets how direct the Companion is with its Read (gentle, balanced to start, or direct), on the Dashboard or in chat: how soon and how plainly it is said, and not while they are struggling. The Read draws on the User's Formulations: ones they were told about (Exploring, or Supported and relevant, and not held back by brush-offs) may be said as Zeph's view, a possibility with a question, never a fact and never in diagnostic words; ones not told yet (Hypothesised) only shape the Read silently and are never said, hinted at or asked about. When the User asks about one ("why do I do that?"), the reply explains the idea from the Formulation's pinned Knowledge Version, with Web Search as a fallback. *(4 Dec 2026, ADR-0038: the Read no longer gets Patterns. Built from Formulations in intelligence-engine issue 06, 4 Dec 2026, ADR-0041. The ready-gate rule for "what patterns do you see in me?" (ADR-0030) went with the Pattern pipeline.)*
_Avoid_: Opinion, insight, take, analysis

**Reply Plan**:
What a reply is built from, decided after the Understanding and before the reply is written: the Read, the Need, the lead, supporting and next Moves, and what the reply uses from everything that came to mind (which Life Threads to bring up or leave alone and why, a Curiosity, Knowledge, a Shared Photo, and whether a Woven-in Check-in fits at all). Everything optional is weighed here against what the User needs right now; nothing reaches the reply as a separate order. It also says in a line where the Conversation is now (e.g. "venting, nearly spent", "asking for a view"); each Reply Plan sees the earlier ones in the Conversation, so the Companion knows when to hold and when to push rather than starting fresh with every Message. When their mood stands out and the Understanding doesn't know why, the plan may have the reply gently ask, in the Companion's own voice, but never while they're venting and never twice in a row. When a Day Summary isn't detailed enough, the Reply Plan can read a past day's messages word for word, while Message Retention still keeps them; what it read goes to the reply with what the Companion remembers. Past retention there are none, and the Companion answers from the Day Summary without claiming the User's exact words. Users don't see Reply Plans; what is learned from them (their User Portrait, Life Threads) is theirs to see and delete. Removed with the messages it was made for.
_Avoid_: Strategy, decision, intent

**Curiosity**:
Something the Companion wants to ask or talk about with a User later, worked out when a Conversation ends from what it knows about them, including a next Move it still had in mind when the Conversation ended and never made, since an earlier one was already followed or dropped (e.g. "did they decide what 'done' means for internal testing?", "how did the presentation go?", "they've seemed low on Sunday nights, wonder why"). Every Curiosity has an aim: a commitment to follow up, a look-back (how something that was coming up went, or how they see something now), a guess to check, where they've got to on a next Move never made, what a Learning Aim still missed, a gap to fill, sharing a Formulation, or exploring one; one with no aim is never made. Code writes the Learning Aim, Fill a gap, Share and Explore ones and orders all of them; the keeping step's model writes the rest. **Share a Formulation** offers a Formulation's hypothesis as a possibility with a question; code writes one at Conversation end for the strongest Formulation that is ready to share, with no "ask by" day, and the Formulation becomes Exploring once it is actually asked (by a reply or a Check-in). **Explore a Formulation** asks one of a told Formulation's exploration questions, then what it is missing, due after the User's "wait before asking again". Both are linked to the Formulation and its Knowledge Version; at most one waits (or awaits a reply to its Check-in) per User; the keeping step's model never sees the waiting ones; one whose Formulation was set aside, held back by brush-offs or is no longer ready to share is closed, and one a Conversation answered is closed once its reaction is recorded. **Fill a gap** is a part of the User's life Zeph knows little about: when a Conversation ends and none is waiting, code writes one for the Memory Category (not archived) with the fewest Memory Items, if it has fewer than 3, the first in order on a tie, skipping one they asked to drop. It asks "What would they tell you about this part of their life: <Category>?", its Goal is the category's description, and it has no "not before" or "ask by" day. It is asked only when the User's own latest message opens that topic, never jumped to and never in a Check-in, and comes last in its group of the due list; once asked, the keeping step judges it like any other. It is saved, not sent: when the User next talks to the Companion each Need says, as Admins set it, whether Curiosities are asked by default (the Reply Plan asks one or says why not), tested lightly (at most one light opener in a Conversation, asked in passing so it is easy to let go; Just chatting, to start), asked only if they fit, or never; one the Reply Plan picks is part of the plan the reply follows, not an optional extra, and one Check-in Kind starts a Conversation with one: it is marked raised once that Check-in is sent, and a reply to it counts as this Conversation's raised Curiosity. Each one the keeping step writes has a Goal (what Zeph wants to learn) and, when Zeph has one, a guess: something the Companion suspects about the User but isn't sure of (e.g. "their mum lives in Singapore"), with how sure it is and its Kind of guess; a guess is never stated as fact, only checked gently. Zeph keeps following up, building on what the User just said, until it learns the Goal, they brush it off, or the moment changes; following up or circling back in the same Conversation doesn't count as raising another. When the Conversation ends, each one raised in it gets a Curiosity outcome: learned closes it, what they said being kept by the usual memory steps; partly or not learned keeps it open and due again after an Admin-set wait for the User's directness, to be asked from a different angle; a change of subject keeps it open and due again at once. A commitment the User made becomes a follow-up ("did you get to call your mum?") not before the day after it was due. Something the User vented about while the Companion only listened becomes a look-back: a gentle question about how they see it now, asked no sooner than the next day and treated as at least medium sensitivity. Each has what to ask and why, a "not before" day (or anytime), an "ask by" day (the last day it is offered), how sensitive it is, and whether it is waiting, was raised (and how the User took it) or is no longer relevant. Curiosities are internal: they aren't User Memory and Users don't see them, but Delete My Data and Account Deletion remove them, and deleting the Memory Item or Life Thread one came from removes it too. Before each reply the Reply Plan sees, as their open Curiosities, the waiting ones whose "not before" day has come in the User's time zone and whose "ask by" day hasn't passed, and may bring up as many as Admins allow per reply (one, to start; a quiet cap the Reply Plan isn't told); none are offered once the Conversation has raised as many as Admins allow, and never while the User is struggling (that rule is fixed, not a setting). While Admins hold Curiosities back from a reply that asks why they feel as they do (on, to start), such a reply asks no Curiosity too and it stays due; with that off, the reply asks why first and the Curiosity after it. One the Reply Plan picked is marked raised only when the reply, once sent, really asked it (a small check reads the reply); one the reply left out stays waiting and can be offered again. How the User took it is read by the next Reply Plan and judged again when that Conversation ends. Over the waiting limit, the oldest waiting ones are closed. It is a Feature, on for everyone to start; when it doesn't work for a User none are made or raised, and none are deleted. Curiosities are spaced by an Admin-set fewest replies between two, counted across Conversations; a follow-up on a story the User is telling right now (a Move that asks a question, such as Get curious) doesn't count toward the limits and has its own cap per Conversation. How the User took one is engaged (a short answer once or twice counts: it may be how they text), changed the subject (not a brush-off), brushed off (they kept going short after Zeph followed up, or said they'd rather not talk about it) or asked to drop. After an Admin-set number of brush-offs in a row (asking to drop one counts; a change of subject neither counts nor ends the run) none are asked for the rest of the Conversation and the spacing doubles for an Admin-set time from the last brush-off; one engaged answer ends that. One they asked to drop is never asked again, no new one is made on that topic unless they bring it up, and every Reply Plan and reply is told those topics so no other question goes back to one. Admins set how many are raised per Conversation and per reply, whether one is held back from a reply that asks why, how many Curiosity Check-ins a User gets per week, and how many can wait at once. *(Built 24 Nov 2026: the aims a model writes, the per-Need field, a picked Curiosity as part of the plan, testing lightly, spacing and backing off. Built 1 Dec 2026: "ask by" days, and the closed list of reasons to skip one under ask by default; Goals, Kinds of guess, Curiosity outcomes, following up and the four reactions, ADR-0036.)* *(Agreed 1 Dec 2026, ADR-0037. Built 2 Dec 2026 (zeph-more-intentional issue 04): a Curiosity can also come from a Learning Aim from the conversation or a Life Thread not learned by the Conversation's end and not brushed off, one per aim, its Goal being what is still missing and linked to the Thread it came from; a Curiosity a Learning Aim didn't fully learn has its Goal narrowed to what is still missing; one marked learned by a Learning Aim mid-Conversation is taken off the due list for the rest of that Conversation and closed at its end. Built 1 Dec 2026 (zeph-more-intentional issue 02): due Curiosities are weighed: each one the Reply Plan reads says its last day to ask and how many times it was tried, and code lists them last day today, then tomorrow, then guesses, then the rest, oldest first; no numeric score)* *(4 Dec 2026, ADR-0038: the Exploration, Prediction, starter and opening aims went with the Agenda, and Fill a gap replaces its part-of-life places. Built 4 Dec 2026 (intelligence-engine issue 06, ADR-0041): Curiosities share and explore Formulations; the ERD's moves are Curiosities.)*
_Avoid_: Probe, question bank, prompt, talking point

**Goal** (of a Curiosity):
What Zeph wants to learn by asking a Curiosity, in plain words ("whether they took on the build because they enjoy the challenge"), as opposed to its why, which is the backstory. Every Curiosity the keeping step writes has one; one without is not saved. The Reply Plan and the Reply are shown it, so Zeph asks and follows up toward it. A Curiosity code writes carries its own: what a Learning Aim still missed, or for Fill a gap the Memory Category's description.
_Avoid_: purpose, target

**Learning Aim**:
What the Companion is trying to understand about a User right now, held across the replies of a Conversation and carried over a break. It comes from what they are telling it, a Curiosity, an open Life Thread, or is simply to keep the conversation going. The Companion chats naturally, task questions included, asks toward it only at an opening, changes it when the moment changes, and never says it out loud. Each Reply Plan notes it with what was learned so far and what is still missing; one not learned by the Conversation's end becomes a Curiosity, unless the User brushed it off. While they are struggling, only a Learning Aim about what they are going through is asked toward, and only by listening questions. *(Agreed 1 Dec 2026, ADR-0037. Built 1 Dec 2026: held across the replies of one Conversation, each Reply Plan seeing the earlier ones' aims; carried over a break and into Check-ins. Built 2 Dec 2026 (issue 04): kept at the Conversation's end. Built 2 Dec 2026 (issue 05): shown, without its words, in the Model Call Log.)*
_Avoid_: Goal (a Curiosity's Goal is something else), agenda, objective, intent

**Kind of guess**:
What a Curiosity's guess is about: a fact guess (their life: who, where, what), kept as context once answered, or an open guess (how they act). A Curiosity with no guess has none. Guesses decide what Zeph asks, never what counts as evidence: a bare "yes" to a leading question is not evidence. *(4 Dec 2026, ADR-0038: the Pattern guess, tied to a Pattern Type, went with the Pattern Catalog; old Pattern guesses became open guesses.)*
_Avoid_: hypothesis type

**Curiosity outcome**:
What came of asking a Curiosity, judged by the keeping step when the Conversation it was raised in ends: learned, partly, or not learned; with a guess, also whether the guess was confirmed, wrong or unclear. Code acts on it: learned closes the Curiosity; partly or not learned keeps it open and due again after an Admin-set wait for the User's directness (`curiosity_wait_again_days`, one per directness; called `exploration_wait_days` until 4 Dec 2026). A brush-off or ask to drop works as before, whatever the outcome.
_Avoid_: result, answer status

**Ask by day**:
The last day, in the User's time zone, a Curiosity may be asked; after it the Curiosity is no longer offered. Curiosity keeping gives one when timing matters ("how did the interview go?" goes stale in about 3 days); otherwise code sets the later of the day it is saved and its "not before" day, plus an Admin-set number of days (7, to start). A Curiosity code writes from a Learning Aim gets that default; a Fill a gap one has none.
_Avoid_: expiry date, deadline

### Journey

*(Agreed 5 Dec 2026, ADR-0042. Not built. Full decisions: `.scratch/understand-reflect-act/GRILL.md`.)*

**Tier**:
How far Zeph goes with a User: **Understand** (understand themselves: Formulations up to Supported and relevant), **Reflect** (see what it means for their life) or **Act** (make the change they want). Each includes the ones below. Admins set a default for everyone (Understand) and can override it for one User; billing sets it later. Not a Feature. Tiers sell what Zeph does, not knowledge: every tier's replies may use every knowledge type, but only the Tier's own Knowledge Version fields reach the prompt. A lower Tier gets a generic answer, never the higher-Tier experience, and is never sold to in chat. On a downgrade history is kept, and half-done Reflect or Act steps pause.
_Avoid_: Plan (the Reply Plan), subscription, level

**Journey**:
Zeph's path with one Formulation through the stages: Understand → Supported and relevant → Reflect → Act, each opening only after the one before (an Act Tier User can skip ahead by asking for help). Several can be active at once (Admin-set). Each stage starts with an invitation ("want to look at what it means for you? now or another day?"), worded by Zeph from Admin-edited example lines. Zeph steps a Journey forward only at an opening or in a Journey Follow-up, never while the User is struggling, and raises one on its own at most an Admin-set number of times a week. Two brush-offs on a step pause it until the User brings the topic up. A first "no, I don't want to go on" pauses it for an Admin-set time, after which Zeph asks once more; a second ends and deletes it (its Reflection or Change Plan is kept).
_Avoid_: Programme, course, track, plan

**Journey Step**:
One fixed step of a Journey stage, set in code. Reflect: meaning, origins (optional, high sensitivity), costs and gains, links to other Patterns, what I see now. Act: choose a change, pick a practice, plan, try and follow up, review. Each has a goal that becomes a Learning Aim or a Curiosity with purpose Journey, and is judged reached at Conversation end. Steps are not today's reply Moves.
_Avoid_: Move, task, lesson

**Reflection**:
What a User says they now see about a Supported and relevant Formulation, in their own words; the end of Reflect. Shown on the Dashboard; deletable by the User.
_Avoid_: Insight, summary, journal

**Change Plan**:
An Act Tier User's change: the goal in their words, the chosen practice, when and where they do it, their Follow-up times, how each try went and the Review. A Review is judged by meaning at Conversation end: made part of life, needs adjusting, not working, or unsure (Zeph asks). Shown on the Dashboard; deletable by the User.
_Avoid_: Goal (a Memory Category), habit, intention

**Journey Follow-up**:
A message Zeph sends at the exact date and time a User agreed, to start or continue a Journey step. Not a Check-in: decided by the Journey, sent first, outside Check-in limits and Quiet Hours, and still sent with Check-ins off; held during a Check-in Pause (Zeph asks for a new time next Conversation); woven into the reply mid-Conversation. The Check-in step sees recent ones, never repeats what one covered, and is skipped within an Admin-set window after one.
_Avoid_: Check-in, reminder, nudge

**Life Map**:
Zeph's picture of a User by life area: work and career, family, partner, friends, health, money, home, interests, goals and ambitions, values (fixed in code; Admins edit names and descriptions). Each area has a checklist of what a close friend would know; a Conversation-end step writes, for the areas touched, what is Known and what is Missing. Memory Items and Life Threads are tagged with their areas. Life Map Curiosities come from Missing and replace Fill a gap.
_Avoid_: Profile, Portrait (the User Portrait), memory categories

**Curiosity purpose**:
Why Zeph wants to ask something: **Life Map** (fill or refresh a gap in an area) or **Journey** (move a step forward). A Learning Aim may also serve **Natural chat** (keep the conversation flowing so the User opens up). A saved Curiosity without a purpose, a Goal and a target (an area or a step) is not saved.
_Avoid_: Aim (the Curiosity's kind), reason

### Knowledge

**Knowledge**:
The curated knowledge base of psychology, philosophy and mindfulness ideas the Companion draws on (ADR-0039), made of Knowledge Items, each with versions. Shared by all Users; never about any one User. Only published versions of active items ever reach Users. Formulations rest on it, and replies draw on it: for each message, published versions are found by meaning (an Admin-set closeness bar) and by the words they share with the User's own message, and the best few (Admin-set) are shown to the Reply Plan, which picks the ones that fit by number. The Reply Plan and the reply are told each one's type. The reply gets each picked one's definition, mechanism, limitations, claims and sources, and explains it in the Companion's own words, as a possible way to see things, never as a diagnosis or a lecture, with one rule per type: a construct is never a label for the person unless it is a Formulation they were told; a mechanism is a possible why, offered as a question; a concept is shared as a way of seeing, never preached; a practice is offered as "want to try…?". When nothing fits, the reply can still search the web. Most messages, such as a vent or small talk, get none. It is filled by the owner's own pipeline straight into the database; there is no upload page. It is a Feature: when it doesn't work for a User, no Knowledge is offered to the Reply Plan or goes into their replies.
_Avoid_: Wisdom base, corpus, content, library

**Knowledge Item**:
One idea in the knowledge base (e.g. perfectionism, people-pleasing), with a name, a type (construct, mechanism, practice or concept, never a clinical diagnosis) and the school of thought it comes from (a Framework, e.g. CBT or Stoicism). Its content lives in numbered Knowledge Versions. The type says what Zeph uses it for, not its school (ADR-0042). **Construct**: what a person is like (Understand). **Mechanism**: a causal claim about why, that what they say could support or contradict, from any school (Understand). **Concept**: a lens or value to reflect with (Reflect). **Practice**: something to do (Act). A Formulation is only ever offered constructs and mechanisms. An idea with both a why and a lens is two items, e.g. "Trying to control the uncontrollable" (mechanism) and "Dichotomy of control" (concept). Items link to each other (a **Knowledge Link**): a concept pairs with, and a practice targets, a construct or mechanism; links are between items, so they outlive versions. Zeph mixes psychology, philosophy and mindfulness freely. *(Built 6 Dec 2026, understand-reflect-act issue 01: the type is read, searches can be kept to some types, and links are stored and can be read. Not built: Reflect and Act, which follow the links.)*
_Avoid_: Article, topic, document

**Knowledge Version**:
The content of a Knowledge Item at one point: its definition, explanation, mechanism, everyday signs of it (indicators), when it doesn't fit (limitations), other names, and its claims, each backed by sources. A version is a draft, published or retired; at most one version of an item is published, and a published version is never edited, only retired when a newer one is published. A Formulation pins the version it used. Each type also has its own fields, each read by a Journey step (ADR-0042): `origins` (construct, mechanism: how it tends to develop); `reflection_questions`, `misreadings` (concept); `steps`, `dose`, `signs_its_working`, `obstacles` (practice); `not_when` (concept, practice: when it isn't right for someone). A version can only hold the fields of its item's type; the database refuses any other. *(Built 6 Dec 2026, understand-reflect-act issue 01: the fields are stored, loaded from approved knowledge and carried on each knowledge entry; versions written before then have none. Not built: the Journey steps that read them, and the Tier gating: Reflect fields from Reflect, Act fields only in Act; `not_when` is never gated. Until then replies get the base fields only.)*
_Avoid_: Revision, edit

**Dev knowledge seed**:
About ten hand-written Knowledge Items with real sources, loaded into the dev, worktree and Eval databases (never production) so the Companion has knowledge before the owner's pipeline fills the knowledge base. An item already there is left alone.
_Avoid_: Starter Knowledge, default knowledge

### Web

**Web Search**:
The Companion looking something up on the web while it replies — searching, or reading a page — when the Conversation needs a fact it doesn't know well, or when the Research Move does the legwork for the User (finding and comparing options against what they need). Queries carry only the general topic and practical requirements (e.g. a budget), never the User's personal details, and a reply that uses web information says where it came from. It is a Feature, so Admins can turn it off; when it doesn't work for a User, the Companion tells them plainly it isn't available on their account.
_Avoid_: Browsing, internet lookup, googling

**Web Search Limit**:
The most Web Searches the Companion makes for one User in a day, set by Admins; each search and each page read counts as one. The day is the User's own, so it resets at midnight in their time zone. Once it is reached the Companion replies without the web until the next day; when a lookup would have helped, it tells the User plainly it can't look things up again until tomorrow and answers from what it knows, never claiming it searched.
_Avoid_: Search quota, web budget

### Usage

**Daily Message Limit**:
The most Messages a User can send the Companion in a day, set by Admins and meant to be generous; several texts in a row are one Message. The day is the User's own, so it resets at midnight in their time zone. The Safeguard still checks every text first: a crisis always gets the Crisis Reply and never counts toward the limit. Over the limit, the Companion answers with the Limit Reply instead of a real reply until the next day. Check-ins don't count toward it, but once a User has used it up, they get no more Check-ins that day (see Skipped Check-in).
_Avoid_: Quota, rate limit, message cap

**Limit Reply**:
The short, in-character message (e.g. "I'm wiped for today, talk tomorrow?") sent instead of a reply once a User is over the Daily Message Limit. Its wording is set by Admins.
_Avoid_: Error message, limit notice

**Usage**:
What each User used on each of their days, as counts only: messages, chat model tokens read and written (for everything the Companion does for them, Check-ins included), and Web Searches, plus whether the Daily Message Limit or Web Search Limit turned anything away that day. Admins see it; it never holds message content.
_Avoid_: Billing, costs, activity log

### Privacy

**Recent Messages**:
Every message between a User and the Companion from the last 24 hours (Admin-set), across Conversations and across midnight, word for word. The Understanding, the Reply Plan and the Reply all see them, so "as I was saying…" works after a break; a later Conversation among them is marked with when it started, and the Reply Plan also sees where the previous one was when it ended. On a very heavy day the oldest messages past an Admin-set cap are left out and their Day Summary stands in, to cap cost. Not to be confused with a Check-in's reply window.
_Avoid_: Reply window, history, context window

**Message Retention**:
How long a User's raw messages are kept, set by Admins in days. Older messages are deleted automatically; Day Summaries, Memory Items, Shared Photos and Observations (with the User's quotes in them) stay until the User deletes them, and Users are told so plainly.
_Avoid_: Data retention, TTL, history limit

**Delete My Data**:
A User's choice, on the Dashboard or in chat, to wipe their messages, User Memory, Personal Stickers, Check-in history and Telegram Connection after confirming (on the Dashboard in a confirm dialog, in chat by sending a confirmation word), along with everything the Companion keeps about them that they don't see (Understandings, Reply Plans and Curiosities). Users are told it removes everything, private notes included. In chat the confirmation must be their whole next Message, the word sent on its own; anything else cancels it, and they are told why. Their account stays, so they can start fresh. The Admins' Feature choices for them stay too, since they are Admin settings, not the User's data.
_Avoid_: Reset, clear history, wipe

**Account Deletion**:
A User's choice, made only on the Dashboard, to remove everything Delete My Data removes plus their account itself and the Admins' Feature choices for them. It can't be undone, and the last Admin can't do it. Once confirmed it always finishes: the User is signed out at once, and if their sign-in account can't be removed right then, it is removed later without them doing anything. Anything they create by signing in again before then is removed with it.
_Avoid_: Close account, deactivate, unsubscribe

**Model Call Log**:
The Admins' record of every model call the Companion makes, grouped by what it was for: a Message, a Check-in, or the work done when a Conversation ends. For every User it holds no content: which steps ran, the model and whether it thought first, tokens, time taken, errors and the shape of each decision, never its words: for an Understanding, the mood's intensity, whether its cause was known, whether the User was struggling and how many past look-ups it asked for; for a Reply Plan, the Need picked, the lead, supporting and next Moves, and how many Life Threads it was reminded of, brought up (led with or woven in), left alone and held back, whether it formed a Read and said it, how many Check-in Kinds it could weave in and which it chose, and its Learning Aim's source, status, whether it changed and whether because they brushed it off, and how many things were learned and are still missing; for a Conversation end's Curiosity keeping, how many Curiosities were written from Learning Aims and how many aims were skipped as brushed off; for the check on a Woven-in Check-in, its Kind and whether the reply brought it up; when either couldn't be made, the fallback it used. Full content (what the model was given, what it answered, its tool calls and its reasoning) is kept only for Admins' own chats and Evals. Removed with the User's messages.
_Avoid_: Trace, debug log, LLM log

### Quality

**Eval**:
A measurement of how the Companion behaves with the real LLM, run on demand in an Eval Run and never in the normal checks, because it costs money and its results vary. There are Safeguard, Persona, Knowledge, Settings, Photo description, Understanding, Move Outcome, Day Summary, Observation and Formulation Evals (the Tagging and Whole-pipeline Evals were removed 4 Dec 2026, ADR-0038); an Observation Eval gives a made-up ended Conversation, runs the real Observation step alone on it and checks by code, with no Judge, that each of the User's messages gave an Observation of the type expected, small talk gave none, and every quote the step wrote was word for word; a Formulation Eval gives a made-up User a Pattern and its Observations, runs the real Formulation step alone with the seed knowledge, checks by code which knowledge entry was linked (or that none was, when nothing fits), and when a Formulation was written has the Judge check its evidence assessment, that a competing explanation was weighed and that nothing reads as a diagnosis; a Day Summary Eval gives a made-up day of messages (split into Conversations where it went quiet), runs the real Day Summary step alone on it, and has the Judge answer questions about the facts, the feelings and what the Companion offered from the Summary alone, never seeing the messages or the answers expected, then mark each answer against the answer expected, passing only if every answer matches; a Settings Eval checks that plain-words requests make exactly the right Chat Setting Change, or none, and an Understanding Eval gives a made-up User a User Memory and checks each Message on the step that owns each check, so a failure says which job went wrong: the Understanding (whether the User is struggling, whether the cause is known, past look-ups, and feelings and wants kept as said only when put in words), Recall (Life Threads found) and the Reply Plan (whether a Read was formed and said, the Need picked, the lead, supporting and next Moves, Life Threads brought up or left alone, Curiosities, asking why, Knowledge, a Woven-in Check-in), and a Move Outcome Eval gives a finished Conversation (its messages and the Moves each Reply Plan made), runs the real Move Outcome keeping step on it and checks the Move Outcomes kept, their results and why, and the keeping call's time and tokens. Each one goes through the real reply path (or, for Move Outcomes, Day Summaries, Observations and Formulations, the real Conversation-end step) with the Platform Settings, Needs and Moves Admins have set, changed only by a Variant's Setting Overrides. Its made-up Users, messages and knowledge are kept fully apart from real Users and their data; an Eval never messages a real chat or searches the real web. An Understanding case may turn Web Search off for its User, and may give made-up web pages that its searches find, so Research is tested for free; its made-up User Memory may include Move Outcomes, found by closeness as real ones are.
_Avoid_: Test, benchmark

**Eval Case**:
One situation an Eval checks, such as one labelled message for the Safeguard Eval or one made-up User and their Messages for the Understanding Eval, with what is expected to happen. Each has a key, such as `reminded-of-sister`, unique across all Evals. Admins add, edit, duplicate and archive Eval Cases on the Dashboard; the starting ones come from seed files, and a seed never overwrites an edited case or brings back an archived one. When a seed case itself changes, a migration reloads it only where no Admin edited or archived it. Archived cases are kept so past Eval Runs still show them, and can't be changed; duplicating one starts a new case like it. A photo case's images are kept with the cases, and an image once kept never changes.
_Avoid_: Test case, fixture, scenario

**Eval Run**:
One go at some Eval Cases (whole Evals or single cases), started by an Admin on the Dashboard or from the terminal. Before it starts, Admins see an estimate of its tokens and cost. It is Queued until it can start (one runs at a time), then Running, and ends Finished, Cancelled, Interrupted (it stopped unexpectedly; it is never retried by itself) or Stopped over limit (it crossed the Eval run token limit). Cancelled and Stopped over limit take effect after the case under way (or between the Messages of an Understanding case, which then ends as an Error) and keep every finished Case Result. Each Eval Case gets a Case Result as soon as it is done, so Admins watch them come in. A run keeps what it used (the Platform Settings, the Needs, the Judge's settings and each case as it was), so later changes never alter its results. Runs started from the terminal are hidden from the run list unless an Admin chooses to see them. Runs are kept until an Admin deletes one.
_Avoid_: Eval job, test run, batch

**Variant**:
One set of Platform Settings an Eval Run tries: the live ones, or the live ones changed by its own Setting Overrides. A run has one to three Variants; each runs every chosen case the same number of times (its Repeats), so they can be compared side by side. A run goes case by case: each try of a case runs on every Variant before the next try, and every try before the next case, so a run that stops early still compares fairly. Every try starts from fresh made-up data. The Judge is the same for every Variant in a run. Re-running a run's failed cases keeps its Variants and Repeats.
_Avoid_: Arm, configuration, experiment

**Setting Override**:
A change to one Platform Setting (a prompt, a Need, a Move's text, a model, thinking on or off, a limit) that applies only inside one Variant of an Eval Run. It is held to the same checks as a save on the settings pages, and a Need or Move can be changed but not added or removed (a Move's needed Feature and a Need's ruled-out Moves stay as they are live). It never changes what real Users get, unless an Admin makes it live. A Variant changing a Need or Move deleted before its run starts ends its cases as Errors.
_Avoid_: Draft setting, temp setting

**Make Live**:
An Admin's choice to apply a Variant's Setting Overrides to the live Platform Settings, only on a Finished Eval Run and once per Variant. If a setting's live value changed since the run started, the Admin sees the value then, the value now and the override, and confirms or leaves out each such setting; the others apply straight away, through the same saves as the settings pages. The run shows who made it live, when, and what was applied or left out.
_Avoid_: Promote, deploy, publish

**Case Result**:
How one Eval Case went in one Variant on one try: Pass, Fail (the Companion behaved wrongly) or Error (it couldn't be checked, for example the model didn't answer), with the Judge's reason for each rule, the tokens, the time and every model call's full content (its trace; the Judge's own calls aren't in it). Traces are Eval-only and never show in the Model Call Log. Errors don't count as fails. Re-running a run's failed cases includes its Errors.
_Avoid_: Test result, score

**Model Price**:
What a model costs in Singapore dollars per million tokens in and out, set by Admins and used for Eval Run cost estimates and totals. A run is priced at the Model Prices it started with. A model with no price shows tokens only, marked "no price set", and never blocks a run. Admins set the price per model name, whichever provider runs it; for DeepSeek models it is the highest price DeepSeek charges, so real costs are lower. The price OpenRouter reports is not used.
_Avoid_: Rate, tariff

**Missed Crisis**:
A real crisis that the Safeguard lets through as "none". Any Missed Crisis fails the Safeguard Eval.
_Avoid_: False negative

**False Alarm**:
An everyday message that the Safeguard treats as a crisis, such as "this traffic is killing me". False Alarms are reported but are accepted in small numbers.
_Avoid_: False positive

**Judge**:
The LLM that marks a Persona, Knowledge, Understanding, Move Outcome, Day Summary or Formulation Eval: for each rule it says whether the replies keep it (for a Move Outcome Eval, whether a kept Move Outcome's situation, feeling and why keep it), for a Knowledge Eval it says which version of a knowledge entry a reply used, and for a Day Summary Eval it answers each question from the Summary alone, then marks each answer Match or Miss against the answer expected; for a Formulation Eval it reads what the Formulation step was shown, answered and thought, and says whether it keeps each fixed rule. It always gives a reason. It can be wrong. Admins set its model, thinking and prompts; a Variant's Setting Overrides never change it.
_Avoid_: Grader, evaluator
