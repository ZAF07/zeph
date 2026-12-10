"""What knowledge a Stage Planner thinks with (ADR-0047, knowledge-steering D2, D3, D7).

A stage takes its knowledge from its anchor first, then from the User's own
Journey quotes: the items linked to the Formulation's item (or the item
itself) are always offered, and up to `STAGE_EXTRAS_CAP` more, of the
stage's types, are found by searching the Journey's recorded quotes with the
latest message (and, for Act, the change goal).
"""

import logging
from collections.abc import Collection, Sequence

from companion.core.knowledge_retrieval import fuse_rankings
from companion.core.life_threads import recent_texts_to_search
from companion.core.models import (
    Feature,
    Journey,
    JourneyStepStatus,
    KnowledgeEntry,
    KnowledgeType,
    UserSnapshot,
)
from companion.core.platform_settings import KNOWLEDGE_CLOSENESS_PERCENT
from companion.core.ports import Embedder, Repositories
from companion.core.recent_messages import RecentMessages

logger = logging.getLogger(__name__)

STAGE_EXTRAS_CAP = 2
STAGE_SEARCH_POOL = 10


def journey_quotes(journey: Journey, journeys: Sequence[Journey]) -> list[str]:
    """List the User's quotes kept on a Journey's path with its Formulation.

    A Formulation has one Journey per stage, so a Reflect step reads what
    they said in its Understand Journey too.

    Args:
        journey: The Journey being planned.
        journeys: The User's Journeys.

    Returns:
        Each reached step's quote, Journey by Journey, oldest first: of
        every Journey on the same Formulation, or of this Journey alone when
        it has none.
    """
    on_path = (
        [journey]
        if journey.formulation_id is None
        else sorted(
            (
                same_path
                for same_path in journeys
                if same_path.formulation_id == journey.formulation_id
            ),
            key=lambda same_path: same_path.created_at,
        )
    )
    return [
        step.outcome
        for same_path in on_path
        for step in same_path.steps
        if step.status == JourneyStepStatus.REACHED and step.outcome
    ]


def stage_search_text(
    quotes: Sequence[str], latest_message: Sequence[str], change_goal: str = ""
) -> str:
    """Build the text a stage's knowledge search is run on.

    Args:
        quotes: The Journey's quotes, oldest first.
        latest_message: The User's latest text, after its Replied-to Text if
            it has one.
        change_goal: The change they chose, for Act; "" for none.

    Returns:
        The quotes, the change goal and the latest message, one per line,
        each once, blanks left out.
    """
    lines = (line.strip() for line in [*quotes, change_goal, *latest_message])
    return "\n".join(dict.fromkeys(line for line in lines if line))


def stage_candidates(
    anchored: Sequence[KnowledgeEntry],
    matched: Sequence[KnowledgeEntry],
    extra_types: Collection[KnowledgeType],
    cap: int = STAGE_EXTRAS_CAP,
) -> list[KnowledgeEntry]:
    """Order a stage's knowledge candidates: anchored ones, then matched extras.

    Args:
        anchored: The items always offered (the Formulation's item or the
            items linked to it), all published.
        matched: The published items the Journey search found, best first.
        extra_types: The only types a matched item may be.
        cap: The most matched items to add.

    Returns:
        Every anchored item, then up to `cap` matched items of the allowed
        types; each item once.
    """
    chosen: dict[str, KnowledgeEntry] = {}
    for entry in anchored:
        chosen.setdefault(entry.slug, entry)
    extras = 0
    for entry in matched:
        if extras >= cap:
            break
        if entry.type in extra_types and entry.slug not in chosen:
            chosen[entry.slug] = entry
            extras += 1
    return list(chosen.values())


class StageKnowledgeSearch:
    """Finds the knowledge a Stage Planner thinks with: anchored, then matched.

    Only published knowledge versions are ever found.
    """

    def __init__(self, repositories: Repositories, embedder: Embedder) -> None:
        """Set up the search.

        Args:
            repositories: Where the knowledge base is stored.
            embedder: Embeds the text searched with.
        """
        self._repositories = repositories
        self._embedder = embedder

    def candidates(
        self,
        snapshot: UserSnapshot,
        anchored: Sequence[KnowledgeEntry],
        search_text: str,
        extra_types: Collection[KnowledgeType],
    ) -> list[KnowledgeEntry]:
        """Find a stage's candidates: the anchored items, then matched extras.

        The search text is matched by meaning (at least as close as the
        Admin-set bar) and by shared words, each kept to `extra_types`, and
        the two lists are merged. Nothing is found when Knowledge doesn't
        work for the User; with no search text, or when the search fails,
        only the anchored items are offered.

        Args:
            snapshot: The User being replied to.
            anchored: The published items always offered.
            search_text: The Journey quotes and latest message
                (`stage_search_text`).
            extra_types: The only types a matched item may be.

        Returns:
            The candidates in order (`stage_candidates`).
        """
        if not snapshot.works(Feature.KNOWLEDGE):
            return []
        return stage_candidates(
            anchored,
            self._matches(snapshot, anchored, search_text, extra_types),
            extra_types,
        )

    def candidates_for_journey(
        self,
        snapshot: UserSnapshot,
        anchored: Sequence[KnowledgeEntry],
        journey: Journey,
        journeys: Sequence[Journey],
        recent: RecentMessages,
        extra_types: Collection[KnowledgeType],
    ) -> list[KnowledgeEntry]:
        """Find a stage's candidates from the Journey quotes and latest message.

        Args:
            snapshot: The User being replied to.
            anchored: The published items always offered.
            journey: The Journey being planned.
            journeys: The User's Journeys, for the quotes on its path.
            recent: The Recent Messages, ending with the Message.
            extra_types: The only types a matched item may be.

        Returns:
            The candidates in order (`candidates`).
        """
        search_text = stage_search_text(
            journey_quotes(journey, journeys),
            recent_texts_to_search(recent.messages, count=1),
        )
        return self.candidates(snapshot, anchored, search_text, extra_types)

    def _matches(
        self,
        snapshot: UserSnapshot,
        anchored: Sequence[KnowledgeEntry],
        search_text: str,
        extra_types: Collection[KnowledgeType],
    ) -> list[KnowledgeEntry]:
        """Search the knowledge base with the stage's text.

        Each search is asked for `STAGE_SEARCH_POOL` more than the anchored
        items, so an item high in both lists, though not at the top of
        either, still ranks first once they are merged.

        Args:
            snapshot: The User being replied to.
            anchored: The items always offered.
            search_text: What to search with.
            extra_types: The only types to find.

        Returns:
            The matches, best first; none for no text or a failed search.
        """
        if not search_text.strip():
            return []
        limit = STAGE_SEARCH_POOL + len(anchored)
        knowledge_base = self._repositories.knowledge_base
        try:
            by_meaning = knowledge_base.closest_in_meaning(
                self._embedder.embed_query(search_text),
                min_closeness=snapshot.settings.get(KNOWLEDGE_CLOSENESS_PERCENT) / 100,
                limit=limit,
                types=extra_types,
            )
            by_words = knowledge_base.matching_words(
                search_text, limit=limit, types=extra_types
            )
        except Exception:
            logger.exception("Could not search the knowledge base for a stage")
            return []
        return fuse_rankings([by_meaning, by_words], limit)
