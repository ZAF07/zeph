# User Memory is always on

Status: accepted (the owner, 3 Dec 2026, intelligence-engine PRD). Built: intelligence-engine issue 05 (4 Dec 2026). Changes ADR-0006 (no User Memory setting in chat).

A User could turn User Memory off, on the Dashboard or in chat, and an Admin could turn it off as a Feature. Off meant Zeph stopped learning but kept using what it had. The Intelligence Engine (ADR-0038) is the core product and is built wholly on User Memory: with it off there are no Observations, Patterns or Formulations, and Zeph has nothing to offer. So User Memory can no longer be turned off, by anyone.

- **No switch anywhere.** The Onboarding switch, the Account and Memories switches, the `turn_user_memory_on_or_off` chat tool, the User Memory Feature (for everyone and per User), `users.user_memory_enabled` and the "Memory off" chat line are removed, with every code branch for "off". A User who had it off, or for whom an Admin had it off, is treated as on from the migration (0133).
- **Users are told plainly.** The AI Notice a User acknowledges at Onboarding says Zeph remembers what they share, and the Onboarding Memory step is now a notice with no switch. The public pages no longer say "with your permission".
- **Control is by deleting.** A User can still delete any single memory (Dashboard or "forget that" in chat), use Delete My Data, or delete their account.
- **Asked to stop remembering, Zeph says it can't.** The reply's settings instructions tell it to say so plainly and name the ways to delete. It never claims it turned memory off.

## Considered Options

- **Keep the switch and let the Intelligence Engine do nothing while off.** Rejected (PRD): Zeph can't work without User Memory, and every step would keep an "off" branch that is never the product.
- **Keep only the Admin's Feature switch.** Rejected: "always on" with a hidden off switch is not always on, and the same branches would stay.

## Consequences

- The one testing User on production loses nothing. If they had User Memory off, Zeph starts learning again from their next Conversation end.
- Consent is now given by acknowledging the AI Notice, not by a switch. A User who doesn't want to be remembered can only delete their data or account.
- Stored Copy and the two settings prompts reload only where no Admin edited them; an edited one is kept and logged, to be merged by hand.
