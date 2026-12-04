# Quotes kept as evidence outlive Message Retention

Status: accepted. Built: Observations (issue 11), the "Things you said" list (issue 13). The "Got it" notice from issue 13 was removed in Pattern pipeline issue 45.

Message Retention deletes a User's raw messages after an Admin-set number of days (30 today). A Pattern's evidence builds over months and must rest on the User's exact words, which code checks against the message. So each Observation keeps its quote, a short span and never the whole message, as User Memory, along with a line on what was going on, written by the model and shown apart from the quote.

## Considered Options

- **Paraphrase once the message is deleted.** Rejected: it loses the word-for-word check, and a paraphrase is the model's reading, not the User's words.
- **Longer Message Retention.** Rejected: it keeps everything to save a few lines.

## Consequences

- Users see every kept quote under "Things you said that Zeph kept", with its line and day and no Pattern named, and can delete it; its Pattern is scored again at once. This holds even while the Pattern itself is hidden.
- Delete My Data and Account Deletion remove all Observations. With User Memory off, none are made (User Memory is always on since 4 Dec 2026, ADR-0040).
- Admins never see quotes, only counts.
- Users are told plainly, wherever Message Retention is explained, that quotes kept as evidence stay until they delete them. Users do not have to accept Pattern noticing: while it is on, it works for every User, new or existing (owner, Pattern pipeline issue 45, 1 Dec 2026). It is a main feature of the platform. This replaces the issue 13 rule that no quote was kept until a User pressed "Got it" on a Dashboard notice; in prod that rule quietly kept noticing off for Users who never opened the Dashboard.
