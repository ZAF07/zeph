import logging
import re
from collections.abc import Sequence
from dataclasses import dataclass
from enum import StrEnum
from itertools import takewhile
from uuid import UUID

from companion.core.knowledge_fit_check import KnowledgeFitCheck
from companion.core.life_threads import incoming_messages
from companion.core.models import (
    ChosenClaim,
    ConversationMessage,
    Feature,
    KnowledgeEntry,
    KnowledgeLookup,
    MessageDirection,
    Tier,
    UserSnapshot,
)
from companion.core.platform_settings import (
    KNOWLEDGE_CLOSENESS_PERCENT,
    KNOWLEDGE_ENTRIES_PER_REPLY,
    KNOWLEDGE_STAND_OUT_POINTS,
    REPLY_KNOWLEDGE_INTRO,
)
from companion.core.ports import Embedder, Repositories

logger = logging.getLogger(__name__)

RANK_FUSION_OFFSET = 60
FIT_CHECK_POOL = 10


@dataclass(frozen=True)
class KnowledgeSearchText:
    """The texts one knowledge search is run on.

    Attributes:
        meaning: Matched against published versions by meaning.
        words: Matched against published versions by the words they share.
    """

    meaning: str
    words: str


def message_texts_to_search(messages: Sequence[ConversationMessage]) -> list[str]:
    """List the texts of the User's current Message, to search knowledge with.

    The Message is every text the User sent since Zeph's last reply, so
    "my friends never ask / like i always reach out first / anyway lol"
    is searched whole, not by "anyway lol" alone. Earlier texts are never
    included, so a long chat's topic doesn't bring the same entries back
    every turn.

    Args:
        messages: The Conversation's messages, oldest first.

    Returns:
        The Message's texts, oldest first, each after its Replied-to Text
        if it has one with words; none if they sent no words since.
    """
    since_last_reply = list(
        takewhile(
            lambda message: message.direction != MessageDirection.OUTGOING,
            reversed(messages),
        )
    )[::-1]
    texts: list[str] = []
    for message in incoming_messages(since_last_reply):
        if message.replied_to is not None and message.replied_to.text:
            texts.append(message.replied_to.text)
        texts.append(message.content)
    return texts


def casual_search_text(means: str, latest_texts: Sequence[str]) -> KnowledgeSearchText:
    """Build the text the Casual knowledge search is run on.

    Only the current Message is searched (`message_texts_to_search`). The
    meaning search adds what the Understanding says the User means, so a
    short "say more" still finds what the chat is about.

    Args:
        means: The Understanding's "They mean" line; "" if it failed.
        latest_texts: The texts of the User's current Message, each after
            its Replied-to Text; empty if they sent no words.

    Returns:
        "They mean" plus the Message to search by meaning, and the Message
        alone to search by words.
    """
    words = "\n".join(latest_texts)
    meaning = "\n".join(text for text in [means.strip(), words] if text)
    return KnowledgeSearchText(meaning=meaning, words=words)


def casual_min_closeness(
    bar_percent: int, average_closeness: float, stand_out_points: int
) -> float:
    """Work out how close an item must be to come up in the Casual search.

    The real embedder puts most items fairly close to any emotional text, so
    passing the closeness bar alone says little. An item must also stand
    out: score at least `stand_out_points` above the average closeness of
    every published item to the same search text. The bar stays the floor.

    Args:
        bar_percent: The Admin-set closeness bar, e.g. 60.
        average_closeness: The average closeness, from 0 to 1, of every
            published item to the search text.
        stand_out_points: How many points above that average an item must
            score; 0 turns the check off.

    Returns:
        The lowest closeness, from 0 to 1, an item may have.
    """
    bar = bar_percent / 100
    if stand_out_points <= 0:
        return bar
    return max(bar, average_closeness + stand_out_points / 100)


def fuse_rankings(
    rankings: Sequence[Sequence[KnowledgeEntry]], limit: int
) -> list[KnowledgeEntry]:
    """Merge several best-first lists of knowledge entries into one.

    Uses reciprocal rank fusion: an entry scores 1 / (60 + its rank) in each
    list it is in, and the scores add up. An entry high in both the meaning
    and the keyword search comes first; ties keep the order they were first
    seen in.

    Args:
        rankings: The lists, each best match first.
        limit: The most entries to return.

    Returns:
        Each entry once, best first.
    """
    scores: dict[UUID, float] = {}
    entries: dict[UUID, KnowledgeEntry] = {}
    for ranking in rankings:
        for rank, entry in enumerate(ranking, start=1):
            entries.setdefault(entry.version_id, entry)
            scores[entry.version_id] = scores.get(entry.version_id, 0.0) + 1 / (
                RANK_FUSION_OFFSET + rank
            )
    best_first = sorted(entries, key=lambda version_id: -scores[version_id])
    return [entries[version_id] for version_id in best_first[: max(limit, 0)]]


class KnowledgeField(StrEnum):
    """A field of a knowledge entry that a prompt may be given."""

    DEFINITION = "definition"
    EXPLANATION = "explanation"
    MECHANISM = "mechanism"
    LIMITATIONS = "limitations"
    APPLICABILITY = "applicability"
    CLAIMS = "claims"
    SOURCES = "sources"
    ORIGINS = "origins"
    REFLECTION_QUESTIONS = "reflection_questions"
    MISREADINGS = "misreadings"
    STEPS = "steps"
    DOSE = "dose"
    SIGNS_ITS_WORKING = "signs_its_working"
    OBSTACLES = "obstacles"
    NOT_WHEN = "not_when"


BASE_FIELDS = frozenset(
    {
        KnowledgeField.DEFINITION,
        KnowledgeField.EXPLANATION,
        KnowledgeField.MECHANISM,
        KnowledgeField.LIMITATIONS,
        KnowledgeField.CLAIMS,
        KnowledgeField.SOURCES,
    }
)
REFLECT_FIELDS = frozenset(
    {
        KnowledgeField.ORIGINS,
        KnowledgeField.REFLECTION_QUESTIONS,
        KnowledgeField.MISREADINGS,
    }
)
ACT_FIELDS = frozenset(
    {
        KnowledgeField.STEPS,
        KnowledgeField.DOSE,
        KnowledgeField.SIGNS_ITS_WORKING,
        KnowledgeField.OBSTACLES,
    }
)


def stage_fields(tier: Tier) -> frozenset[KnowledgeField]:
    """List the Reflect and Act fields a Tier or stage includes.

    Args:
        tier: The Tier, or the deepest stage a step reads.

    Returns:
        The Reflect fields from Reflect, and the Act fields too in Act.
    """
    fields: set[KnowledgeField] = set()
    if tier.includes(Tier.REFLECT):
        fields |= REFLECT_FIELDS
    if tier.includes(Tier.ACT):
        fields |= ACT_FIELDS
    return frozenset(fields)


def fields_through(stage: Tier) -> frozenset[KnowledgeField]:
    """List the fields a step reads when it reads every field up to a stage.

    Args:
        stage: The deepest stage whose fields it reads.

    Returns:
        The base fields, with the Reflect and Act fields the stage includes.
    """
    return BASE_FIELDS | stage_fields(stage)


def allowed_fields(
    tier: Tier, fields: frozenset[KnowledgeField]
) -> frozenset[KnowledgeField]:
    """Hold the fields a step reads to the User's Tier; safety always passes.

    Args:
        tier: The User's Tier.
        fields: The fields the step reads.

    Returns:
        Those the Tier includes, plus `not_when`.
    """
    gated = REFLECT_FIELDS | ACT_FIELDS
    return frozenset(
        {*(fields - gated), *(fields & stage_fields(tier)), KnowledgeField.NOT_WHEN}
    )


def format_knowledge_entry(entry: KnowledgeEntry, tier: Tier, step_reads: Tier) -> str:
    """Write one knowledge entry for a prompt, every field up to a stage.

    Every Tier gets the base fields (definition, explanation, mechanism,
    limitations, claims and sources). The Reflect fields are added when both
    the User's Tier and the step include Reflect, the Act fields when both
    include Act; `not_when` always is.

    Args:
        entry: The published knowledge version.
        tier: The User's Tier.
        step_reads: The deepest stage whose fields the step reads, e.g.
            `Tier.ACT` for everyday replies, `Tier.UNDERSTAND` for a step that
            reads only the base fields.

    Returns:
        Its name, type and version, then each allowed field that is filled.
    """
    return format_knowledge_fields(entry, tier, fields_through(step_reads))


def knowledge_header(entry: KnowledgeEntry) -> str:
    """Write a knowledge entry's first line: its name, type and version.

    It names the knowledge version, so the Model Call Log shows which one a
    prompt used.

    Args:
        entry: The published knowledge version.

    Returns:
        E.g. "Perfectionism (construct, knowledge version ..., v1, CBT)".
    """
    framework = f", {entry.framework}" if entry.framework else ""
    return (
        f"{entry.name} ({entry.type.value}, knowledge version {entry.version_id}, "
        f"v{entry.version}{framework})"
    )


def format_knowledge_fields(
    entry: KnowledgeEntry, tier: Tier, fields: frozenset[KnowledgeField]
) -> str:
    """Write one knowledge entry for a prompt, with only the fields allowed.

    Fields are gated by Tier through `allowed_fields`, the one Tier gate: a
    field reaches the prompt only when the step reads it and the User's Tier
    includes its stage (Reflect for `origins`, `reflection_questions`,
    `misreadings`; Act for `steps`, `dose`, `signs_its_working`,
    `obstacles`). `not_when` is always added: safety is never held back.

    Args:
        entry: The published knowledge version.
        tier: The User's Tier.
        fields: The fields the step reads.

    Returns:
        Its name, type and version, then each allowed field that is filled,
        one per line or list.
    """
    allowed = allowed_fields(tier, fields)
    lines = [knowledge_header(entry)]
    if KnowledgeField.DEFINITION in allowed:
        lines.append(f"What it is: {entry.definition}")
    if KnowledgeField.EXPLANATION in allowed:
        lines.append(f"More about it: {entry.explanation}")
    if KnowledgeField.MECHANISM in allowed and entry.mechanism:
        lines.append(f"How it works: {entry.mechanism}")
    if KnowledgeField.LIMITATIONS in allowed and entry.limitations:
        lines.append(f"When it doesn't fit: {' '.join(entry.limitations)}")
    if KnowledgeField.APPLICABILITY in allowed and entry.applicability:
        lines.append(f"When it fits: {' '.join(entry.applicability)}")
    if KnowledgeField.CLAIMS in allowed and entry.claims:
        lines.append("Claims:")
        lines.extend(
            f"- {claim.statement} ({claim.type}, "
            f"{readable_status(claim.epistemic_status)})"
            for claim in entry.claims
        )
    if KnowledgeField.SOURCES in allowed and entry.sources:
        lines.append(f"Sources: {'; '.join(entry.sources)}")
    lines.extend(describe_reflect_fields(entry, allowed))
    lines.extend(describe_act_fields(entry, allowed))
    if entry.not_when:
        lines.append("Not right when:")
        lines.extend(f"- {note.situation}: {note.why}" for note in entry.not_when)
    return "\n".join(lines)


def describe_reflect_fields(
    entry: KnowledgeEntry, allowed: frozenset[KnowledgeField]
) -> list[str]:
    """Write an entry's Reflect fields: origins, reflection questions, misreadings.

    Args:
        entry: The published knowledge version.
        allowed: The fields that may be written.

    Returns:
        The lines for the allowed fields that are filled; none if none are.
    """
    lines: list[str] = []
    if KnowledgeField.ORIGINS in allowed and entry.origins:
        lines.append("Origins:")
        lines.extend(
            f"- {origin.route}: {origin.looked_like}" for origin in entry.origins
        )
    if KnowledgeField.REFLECTION_QUESTIONS in allowed and entry.reflection_questions:
        lines.append("Reflection questions:")
        lines.extend(
            f"- {question.question} (about {question.about})"
            for question in entry.reflection_questions
        )
    if KnowledgeField.MISREADINGS in allowed and entry.misreadings:
        lines.append("Misreadings:")
        lines.extend(
            f"- {misreading.misreading} What it says instead: {misreading.correction}"
            for misreading in entry.misreadings
        )
    return lines


def describe_act_fields(
    entry: KnowledgeEntry, allowed: frozenset[KnowledgeField]
) -> list[str]:
    """Write an entry's Act fields: steps, dose, signs it's working, obstacles.

    Args:
        entry: The published knowledge version.
        allowed: The fields that may be written.

    Returns:
        The lines for the allowed fields that are filled; none if none are.
    """
    lines: list[str] = []
    if KnowledgeField.STEPS in allowed and entry.steps:
        lines.append("Steps:")
        lines.extend(
            f"{number}. {step.do} ({step.how_long}). Notice: {step.notice}"
            for number, step in enumerate(entry.steps, start=1)
        )
    if KnowledgeField.DOSE in allowed and entry.dose is not None:
        lines.append(
            f"Dose: {entry.dose.how_long}, {entry.dose.how_often}; try it for "
            f"{entry.dose.try_for}"
        )
    if KnowledgeField.SIGNS_ITS_WORKING in allowed and entry.signs_its_working:
        lines.append("Signs it's working:")
        lines.extend(f"- {sign}" for sign in entry.signs_its_working)
    if KnowledgeField.OBSTACLES in allowed and entry.obstacles:
        lines.append("Obstacles:")
        lines.extend(
            f"- {obstacle.obstacle}: {obstacle.feels_like} Way through: "
            f"{obstacle.way_through}"
            for obstacle in entry.obstacles
        )
    return lines


REPLY_KNOWLEDGE_LINE = (
    "What you know that bears on this, as you planned it. Voice it in your "
    "own words without changing what it says, and never say anything the "
    '"Never say" lines rule out:'
)
NEVER_SAY_HEADING = "Never say:"
WHERE_IT_COMES_FROM_HEADING = (
    "Where it comes from, since they asked. Say how sure each one is:"
)


def readable_status(epistemic_status: str) -> str:
    """Write how well a claim is backed in plain words.

    Args:
        epistemic_status: E.g. "well_established".

    Returns:
        E.g. "well established".
    """
    return epistemic_status.replace("_", " ")


def format_knowledge_for_planner(number: int, entry: KnowledgeEntry, tier: Tier) -> str:
    """Write one knowledge entry in full, as a Planner thinks with it.

    The Planner sees what it needs to judge fit and use it as a lens: the
    definition, when it fits, how it works, when it doesn't fit and each
    claim, numbered so it can name the ones to state. The Reflect and Act
    fields the User's Tier includes are shown, gated by `allowed_fields`;
    `not_when` is always shown. The version is named so the Model Call Log
    shows which one it saw. Sources are left out: code adds them to the
    claims it names.

    Args:
        number: The number the Planner chooses it by.
        entry: The published knowledge version.
        tier: The User's Tier.

    Returns:
        E.g. "[1] Should statements (mechanism, knowledge version ..., v1,
        REBT)" then a line per filled field, with claims as "[1.2] ...".
    """
    allowed = allowed_fields(tier, stage_fields(Tier.ACT))
    lines = [f"[{number}] {knowledge_header(entry)}", f"What it is: {entry.definition}"]
    if entry.applicability:
        lines.append(f"When it fits: {' '.join(entry.applicability)}")
    if entry.mechanism:
        lines.append(f"How it works: {entry.mechanism}")
    if entry.limitations:
        lines.append(f"When it doesn't fit: {' '.join(entry.limitations)}")
    if entry.claims:
        lines.append("Claims:")
        lines.extend(
            f"[{number}.{claim_number}] {claim.statement} ({claim.type}, "
            f"{readable_status(claim.epistemic_status)})"
            for claim_number, claim in enumerate(entry.claims, start=1)
        )
    lines.extend(describe_reflect_fields(entry, allowed))
    lines.extend(describe_act_fields(entry, allowed))
    if entry.not_when:
        lines.append("Not right when:")
        lines.extend(f"- {note.situation}: {note.why}" for note in entry.not_when)
    return "\n".join(lines)


def plain_words(text: str) -> str:
    """Write text as lower-case words only, for matching a name in it.

    Args:
        text: E.g. '"Should" statements'.

    Returns:
        E.g. " should statements ", with a space at each end.
    """
    return f" {' '.join(re.findall(r'[a-z0-9]+', text.lower()))} "


def point_names_an_idea(lookup: KnowledgeLookup) -> bool:
    """Say whether a Planner's knowledge point names an idea.

    It does when the Planner said so, or when the point uses a chosen
    entry's name, whatever its case or punctuation.

    Args:
        lookup: What the Planner chose.

    Returns:
        True if the point names an idea.
    """
    point = plain_words(lookup.point)
    return lookup.names_idea or any(
        plain_words(chosen.name) in point for chosen in lookup.entries
    )


def never_say_lines(entries: Sequence[KnowledgeEntry]) -> list[str]:
    """List the lines a reply must never break: limitations and `not_when`.

    Args:
        entries: The chosen, still published entries.

    Returns:
        One line per limitation and per `not_when` note, each once.
    """
    lines: list[str] = []
    for entry in entries:
        lines.extend(f"- {limitation}" for limitation in entry.limitations)
        lines.extend(
            f"- Not right when {note.situation}: {note.why}" for note in entry.not_when
        )
    return list(dict.fromkeys(lines))


def chosen_claim_lines(
    claims: Sequence[ChosenClaim], entries: Sequence[KnowledgeEntry]
) -> list[str]:
    """Write the claims a Planner chose, each with its sources and how sure.

    A claim whose entry is no longer published, or whose number isn't one
    of its claims, is left out.

    Args:
        claims: The claims chosen.
        entries: The chosen, still published entries.

    Returns:
        E.g. "- Demands are linked to low mood (how sure: mixed evidence).
        Sources: ...", each once.
    """
    by_version = {entry.version_id: entry for entry in entries}
    lines: list[str] = []
    for chosen in claims:
        entry = by_version.get(chosen.version_id)
        if entry is None or not 1 <= chosen.number <= len(entry.claims):
            continue
        claim = entry.claims[chosen.number - 1]
        sources = f" Sources: {'; '.join(entry.sources)}" if entry.sources else ""
        lines.append(
            f"- {claim.statement} (how sure: "
            f"{readable_status(claim.epistemic_status)}).{sources}"
        )
    return list(dict.fromkeys(lines))


def format_knowledge_for_reply(
    lookup: KnowledgeLookup, entries: Sequence[KnowledgeEntry], struggling: bool
) -> str:
    """Write the Knowledge the Reply Brief carries: the Planner's point.

    The reply never gets a raw entry. It gets the Planner's point, the
    "never say" lines of the entries behind it and, when the User asked
    where an idea comes from, the claims chosen with their sources and how
    sure each is. While the User is struggling a point that names an idea
    is dropped; a point that only shapes a question stays, and claims they
    asked about still go.

    Args:
        lookup: What the Planner chose.
        entries: The chosen entries still published.
        struggling: Whether the Understanding found the User struggling.

    Returns:
        The Knowledge for the reply's guidance; "" when there is no point
        or claim to give, no entry is still published, or the point was
        dropped.
    """
    if not entries:
        return ""
    point = "" if struggling and point_names_an_idea(lookup) else lookup.point
    claim_lines = chosen_claim_lines(lookup.claims, entries)
    if not point and not claim_lines:
        return ""
    parts = [REPLY_KNOWLEDGE_LINE]
    if point:
        parts.append(point)
    never_say = never_say_lines(entries)
    if never_say:
        parts.append("\n".join([NEVER_SAY_HEADING, *never_say]))
    if claim_lines:
        parts.append("\n".join([WHERE_IT_COMES_FROM_HEADING, *claim_lines]))
    return "\n".join(parts)


def format_knowledge(entries: Sequence[KnowledgeEntry], intro: str, tier: Tier) -> str:
    """Write the Knowledge part of the reply instructions.

    Everyday replies read every stage's fields, so the User's Tier alone
    decides which reach the reply.

    Args:
        entries: The chosen, still published knowledge entries.
        intro: The Admin-set line that tells the model how to use them.
        tier: The User's Tier.

    Returns:
        The Knowledge section, or "" if there is nothing to give.
    """
    if not entries:
        return ""
    return (
        intro
        + "\n\n"
        + "\n\n".join(
            format_knowledge_entry(entry, tier, step_reads=Tier.ACT)
            for entry in entries
        )
    )


class KnowledgeRetrieval:
    """Finds knowledge entries for a reply, by meaning and by keyword.

    Only published knowledge versions are ever found.
    """

    def __init__(
        self,
        repositories: Repositories,
        embedder: Embedder,
        fit_check: KnowledgeFitCheck,
    ) -> None:
        """Set up knowledge retrieval.

        Args:
            repositories: Where the knowledge base is stored.
            embedder: Embeds the text searched with.
            fit_check: Keeps only the entries found that fit the Message.
        """
        self._repositories = repositories
        self._embedder = embedder
        self._fit_check = fit_check

    def candidates(
        self, snapshot: UserSnapshot, conversation_id: UUID, means: str
    ) -> list[KnowledgeEntry]:
        """Find the knowledge entries the Casual Planner may choose from.

        The Act Direct ask uses them too. The search uses
        `casual_search_text` on the current Message
        (`message_texts_to_search`): published versions are matched by
        meaning to what the User means plus the Message, and by the words
        they share with the Message. A meaning match must pass the
        Admin-set closeness bar and stand out from the average of every
        published version by `knowledge_stand_out_points`
        (`casual_min_closeness`). The two lists are merged into a pool of
        `FIT_CHECK_POOL`, the Knowledge Fit Check keeps the ones that fit,
        and at most `knowledge_entries_per_reply` of those are kept. Nothing
        is found when Knowledge doesn't work for the User or they sent no
        words. If the search fails the reply goes ahead without them.

        Args:
            snapshot: The User being replied to.
            conversation_id: The Conversation the Message is in.
            means: What the Understanding says they mean; "" if it failed.

        Returns:
            The entries, best fit first.
        """
        if not snapshot.works(Feature.KNOWLEDGE):
            return []
        message_texts = message_texts_to_search(
            self._repositories.conversations.list_messages(conversation_id)
        )
        search = casual_search_text(means, message_texts)
        if not search.words.strip():
            return []
        settings = snapshot.settings
        limit = settings.get(KNOWLEDGE_ENTRIES_PER_REPLY)
        if limit < 1:
            return []
        pool_size = max(limit, FIT_CHECK_POOL)
        stand_out_points = settings.get(KNOWLEDGE_STAND_OUT_POINTS)
        knowledge_base = self._repositories.knowledge_base
        try:
            embedding = self._embedder.embed_query(search.meaning)
            average = (
                knowledge_base.average_closeness(embedding)
                if stand_out_points > 0
                else 0.0
            )
            by_meaning = knowledge_base.closest_in_meaning(
                embedding,
                min_closeness=casual_min_closeness(
                    settings.get(KNOWLEDGE_CLOSENESS_PERCENT), average, stand_out_points
                ),
                limit=pool_size,
            )
            by_words = knowledge_base.matching_words(search.words, limit=pool_size)
        except Exception:
            logger.exception("Knowledge retrieval could not search the knowledge base")
            return []
        pool = fuse_rankings([by_meaning, by_words], pool_size)
        return self._fit_check.keep(snapshot, means, message_texts, pool)[:limit]

    def recall(self, snapshot: UserSnapshot, lookup: KnowledgeLookup | None) -> str:
        """Write the knowledge entries a Stage Planner chose, in full.

        Only the Stage Planners still give the reply raw entries, until they
        write a knowledge point (knowledge-steering issues 04 to 06). An
        entry no longer published since it was chosen is left out.

        Args:
            snapshot: The User being replied to.
            lookup: The entries the Stage Planner chose; None for none.

        Returns:
            The Knowledge section for the reply instructions; "" if none.
        """
        if lookup is None or not snapshot.works(Feature.KNOWLEDGE):
            return ""
        entries = self._repositories.knowledge_base.published(
            [chosen.version_id for chosen in lookup.entries]
        )
        return format_knowledge(
            entries, snapshot.settings.get(REPLY_KNOWLEDGE_INTRO), snapshot.tier
        )

    def recall_point(
        self, snapshot: UserSnapshot, lookup: KnowledgeLookup | None, struggling: bool
    ) -> str:
        """Write the Knowledge a Planner chose as the Reply Brief carries it.

        The reply gets the Planner's point, the "never say" lines and any
        claims asked about, never a raw entry (see
        `format_knowledge_for_reply`). An entry no longer published since
        it was chosen is left out.

        Args:
            snapshot: The User being replied to.
            lookup: What the Planner chose; None for none.
            struggling: Whether the Understanding found the User struggling.

        Returns:
            The knowledge point for the reply's guidance; "" if none.
        """
        if lookup is None or not snapshot.works(Feature.KNOWLEDGE):
            return ""
        entries = self._repositories.knowledge_base.published(
            [chosen.version_id for chosen in lookup.entries]
        )
        return format_knowledge_for_reply(lookup, entries, struggling)
