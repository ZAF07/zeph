# Batch: second batch (2026-12-04)

Proposed 2026-12-04, for the owner to pick from. None repeat the 10 seeded items or the 20 in `2026-12-04-first-batch.md`.

| slug | name | type | framework | domain | why it earns a place |
|---|---|---|---|---|---|
| emotional-reasoning | Emotional reasoning | mechanism | cognitive-behavioural-therapy | psychology | "I feel like a failure, so I must be one": treating a feeling as proof. Easy to hear in chat. |
| should-statements | "Should" statements | mechanism | cognitive-behavioural-therapy | psychology | Rigid rules for self and others ("I should be over this") that bring guilt and resentment. |
| personalisation | Personalisation | mechanism | cognitive-behavioural-therapy | psychology | Taking blame for things outside one's control ("it's my fault they're upset"). |
| safety-behaviours | Safety behaviours | mechanism | cognitive-behavioural-therapy | psychology | Small habits that ease fear now but keep it going (over-preparing, rehearsing, avoiding eye contact). |
| affect-labelling | Naming feelings (affect labelling) | practice | emotion-regulation-research | psychology | Putting a feeling into words can soften it; lab evidence plus a simple thing to try. |
| rejection-sensitivity | Rejection sensitivity | construct | interpersonal-psychology | psychology | Expecting, spotting and reacting strongly to rejection; well studied, distinct from attachment styles. |
| social-comparison | Social comparison | mechanism | interpersonal-psychology | psychology | Measuring yourself against others (often online); long research line since Festinger. |
| shame-and-guilt | Shame and guilt | construct | interpersonal-psychology | psychology | "I did a bad thing" vs "I am bad": the difference changes what helps. |
| savouring | Savouring | practice | positive-psychology | psychology | Stretching out good moments; studied practice, balances the many problem-focused items. |
| gratitude-practice | Gratitude practice | practice | positive-psychology | psychology | Widely tried; meta-analyses show small but real effects, so it needs honest limitations. |
| examining-impressions | Examining impressions | practice | stoicism | philosophy | Epictetus's pause before agreeing with a first reaction; a practical Stoic tool. |
| evening-review | The evening review | practice | stoicism | philosophy | Seneca's kind, end-of-day look back (De Ira 3.36); gentle self-reflection. |
| golden-mean | The golden mean | concept | virtue-ethics | philosophy | Virtue as the middle between too much and too little; reframes "nice vs pushover", "brave vs reckless". |
| three-kinds-of-friendship | Three kinds of friendship | concept | virtue-ethics | philosophy | Aristotle's friendships of use, pleasure and character (NE VIII); helps make sense of friendships fading. |
| the-absurd | The absurd | concept | existentialism | philosophy | Camus: living fully without a given meaning; speaks to "what's the point" moods without diagnosing. |
| kinds-of-desire | Kinds of desire | concept | epicureanism | philosophy | Epicurus sorts wants into natural/necessary and empty; reframes chasing more money, status, stuff. |
| breathing-space | The three-minute breathing space | practice | mindfulness | mindfulness | Short MBCT practice for a stressful moment; fits daily life better than long sits. |
| second-arrow | The second arrow | concept | mindfulness | mindfulness | Pain vs the suffering we add on top (Sallatha Sutta); a clear, memorable reframe. |
| impermanence | Impermanence | concept | mindfulness | mindfulness | "This too will change"; core Buddhist teaching, useful for stuck feelings and losses. |
| non-attachment | Non-attachment | concept | mindfulness | mindfulness | Holding wants and outcomes loosely; has a research measure (Sahdra), not the same as not caring. |

## New frameworks needed

Owner to approve; then add to `../src/companion/seed/approved_knowledge/frameworks.json`.

**positive-psychology** (psychology)
- name: Positive psychology
- description: Research on what helps people do well, not only on what goes wrong: positive emotions, strengths, meaning, good relationships, and practices such as savouring and gratitude that may build them.
- purpose: Offer small, tested things a person can try to notice and build on what is already good in their life, alongside work on what troubles them.
- limitations: Many effects are small and some early findings have not held up. Practices can feel forced or dismissive when someone is struggling, and "think positive" must never replace taking a problem seriously. Zeph should suggest, not prescribe.

**epicureanism** (philosophy)
- name: Epicureanism
- description: An ancient Greek philosophy holding that a good life is a calm and pleasant one, reached by understanding which desires are natural and easy to meet, enjoying simple pleasures and friendship, and letting go of needless fears.
- purpose: Help a person look at what they want and fear, and ask which wants actually add to a calm life and which keep them chasing.
- limitations: An ancient view of the good life, not a tested treatment. "Pleasure" here means calm and freedom from pain, not indulgence, and the advice to withdraw from public life does not suit everyone. Zeph should offer it as one way of seeing things.

## Cut, and why

- `discounting-the-positive`, `labelling`, `overgeneralisation`: more CBT thinking traps would crowd the batch; the next batch can take them.
- `spotlight-effect`: overlaps `mind-reading` for now.
- `reassurance-seeking`: covered inside `anxious-attachment`.
- `cognitive-defusion`: too close to the seeded `decentering`.
- `committed-action`: overlaps `values-clarification` and `behavioural-activation`.
- `implementation-intentions`: strong evidence, but needs a goal-pursuit framework; next batch.
- `basic-psychological-needs` (self-determination theory): needs its own framework; next batch.
- `hedonic-adaptation`: overlaps `kinds-of-desire` and `savouring`.
- `growth-mindset`: effects much smaller than claimed, replication disputes.
- `ego-depletion`: failed large replications.
- `burnout`, `compassion-fatigue`, `moral-injury`: too close to clinical or occupational labels.
- `rain` (Recognise, Allow, Investigate, Nurture): popular but thin research.
- `sympathetic-joy` (mudita): thin research; `loving-kindness` covers the family for now.
- `authenticity`: hard to pin down apart from `bad-faith`.
