import logging
from collections.abc import Sequence
from uuid import UUID

from companion.core.life_threads import recent_texts_to_search
from companion.core.models import (
    Feature,
    KnowledgeEntry,
    KnowledgeLookup,
    Tier,
    UserSnapshot,
)
from companion.core.platform_settings import (
    KNOWLEDGE_CLOSENESS_PERCENT,
    KNOWLEDGE_ENTRIES_PER_REPLY,
    LIFE_THREADS_TEXTS_TO_SEARCH,
    REPLY_KNOWLEDGE_INTRO,
)
from companion.core.ports import Embedder, Repositories

logger = logging.getLogger(__name__)

RANK_FUSION_OFFSET = 60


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


def format_knowledge_entry(entry: KnowledgeEntry, tier: Tier, step_reads: Tier) -> str:
    """Write one knowledge entry for a prompt, with only the fields allowed.

    This is the only place knowledge fields are gated by Tier. Every Tier
    gets the base fields (definition, explanation, mechanism, limitations,
    claims and sources). The Reflect fields (`origins`,
    `reflection_questions`, `misreadings`) are added when both the User's
    Tier and the step include Reflect; the Act fields (`steps`, `dose`,
    `signs_its_working`, `obstacles`) when both include Act. `not_when` is
    always added: safety is never held back. It names the knowledge version,
    so the Model Call Log shows which one a prompt used.

    Args:
        entry: The published knowledge version.
        tier: The User's Tier.
        step_reads: The deepest stage whose fields the step reads, e.g.
            `Tier.ACT` for everyday replies, `Tier.UNDERSTAND` for a step that
            reads only the base fields.

    Returns:
        Its name, type and version, then each allowed field that is filled,
        one per line or list.
    """
    framework = f", {entry.framework}" if entry.framework else ""
    lines = [
        f"{entry.name} ({entry.type.value}, knowledge version {entry.version_id}, "
        f"v{entry.version}{framework})",
        f"What it is: {entry.definition}",
        f"More about it: {entry.explanation}",
    ]
    if entry.mechanism:
        lines.append(f"How it works: {entry.mechanism}")
    if entry.limitations:
        lines.append(f"When it doesn't fit: {' '.join(entry.limitations)}")
    if entry.claims:
        lines.append("Claims:")
        lines.extend(
            f"- {claim.statement} ({claim.type}, "
            f"{claim.epistemic_status.replace('_', ' ')})"
            for claim in entry.claims
        )
    if entry.sources:
        lines.append(f"Sources: {'; '.join(entry.sources)}")
    if tier.includes(Tier.REFLECT) and step_reads.includes(Tier.REFLECT):
        lines.extend(describe_reflect_fields(entry))
    if tier.includes(Tier.ACT) and step_reads.includes(Tier.ACT):
        lines.extend(describe_act_fields(entry))
    if entry.not_when:
        lines.append("Not right when:")
        lines.extend(f"- {note.situation}: {note.why}" for note in entry.not_when)
    return "\n".join(lines)


def describe_reflect_fields(entry: KnowledgeEntry) -> list[str]:
    """Write an entry's Reflect fields: origins, reflection questions, misreadings.

    Args:
        entry: The published knowledge version.

    Returns:
        The lines for the fields that are filled; none if none are.
    """
    lines: list[str] = []
    if entry.origins:
        lines.append("Origins:")
        lines.extend(
            f"- {origin.route}: {origin.looked_like}" for origin in entry.origins
        )
    if entry.reflection_questions:
        lines.append("Reflection questions:")
        lines.extend(
            f"- {question.question} (about {question.about})"
            for question in entry.reflection_questions
        )
    if entry.misreadings:
        lines.append("Misreadings:")
        lines.extend(
            f"- {misreading.misreading} What it says instead: {misreading.correction}"
            for misreading in entry.misreadings
        )
    return lines


def describe_act_fields(entry: KnowledgeEntry) -> list[str]:
    """Write an entry's Act fields: steps, dose, signs it's working, obstacles.

    Args:
        entry: The published knowledge version.

    Returns:
        The lines for the fields that are filled; none if none are.
    """
    lines: list[str] = []
    if entry.steps:
        lines.append("Steps:")
        lines.extend(
            f"{number}. {step.do} ({step.how_long}). Notice: {step.notice}"
            for number, step in enumerate(entry.steps, start=1)
        )
    if entry.dose is not None:
        lines.append(
            f"Dose: {entry.dose.how_long}, {entry.dose.how_often}; try it for "
            f"{entry.dose.try_for}"
        )
    if entry.signs_its_working:
        lines.append("Signs it's working:")
        lines.extend(f"- {sign}" for sign in entry.signs_its_working)
    if entry.obstacles:
        lines.append("Obstacles:")
        lines.extend(
            f"- {obstacle.obstacle}: {obstacle.feels_like} Way through: "
            f"{obstacle.way_through}"
            for obstacle in entry.obstacles
        )
    return lines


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

    def __init__(self, repositories: Repositories, embedder: Embedder) -> None:
        """Set up knowledge retrieval.

        Args:
            repositories: Where the knowledge base is stored.
            embedder: Embeds the text searched with.
        """
        self._repositories = repositories
        self._embedder = embedder

    def candidates(
        self, snapshot: UserSnapshot, conversation_id: UUID, meaning: str
    ) -> list[KnowledgeEntry]:
        """Find the knowledge entries the Reply Plan may choose from.

        The search uses the same texts as Recall: what the User means and
        the Admin-set number of their latest texts in the Conversation, each
        after the text it replies to. Published versions are matched by
        meaning (at least as close as the Admin-set bar) and by the words
        they share with the User's own texts, and the two lists are merged;
        at most `knowledge_entries_per_reply` are kept. Nothing is found when
        Knowledge doesn't work for the User or they sent no words. If the
        search fails the reply goes ahead without them.

        Args:
            snapshot: The User being replied to.
            conversation_id: The Conversation the Message is in.
            meaning: What the Understanding says they mean; "" if it failed.

        Returns:
            The entries, best match first.
        """
        if not snapshot.works(Feature.KNOWLEDGE):
            return []
        texts = recent_texts_to_search(
            self._repositories.conversations.list_messages(conversation_id),
            snapshot.settings.get(LIFE_THREADS_TEXTS_TO_SEARCH),
        )
        joined_texts = "\n".join(texts)
        if not joined_texts.strip():
            return []
        settings = snapshot.settings
        limit = settings.get(KNOWLEDGE_ENTRIES_PER_REPLY)
        if limit < 1:
            return []
        knowledge_base = self._repositories.knowledge_base
        try:
            by_meaning = knowledge_base.closest_in_meaning(
                self._embedder.embed_query(
                    "\n".join([meaning, *texts] if meaning else texts)
                ),
                min_closeness=settings.get(KNOWLEDGE_CLOSENESS_PERCENT) / 100,
                limit=limit,
            )
            by_words = knowledge_base.matching_words(joined_texts, limit=limit)
        except Exception:
            logger.exception("Knowledge retrieval could not search the knowledge base")
            return []
        return fuse_rankings([by_meaning, by_words], limit)

    def recall(self, snapshot: UserSnapshot, lookup: KnowledgeLookup | None) -> str:
        """Write the knowledge entries the Reply Plan chose, in full.

        An entry no longer published since it was chosen is left out.

        Args:
            snapshot: The User being replied to.
            lookup: The entries the Reply Plan chose; None for none.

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
