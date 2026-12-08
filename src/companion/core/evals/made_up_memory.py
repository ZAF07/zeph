from collections.abc import Mapping, Sequence
from datetime import datetime, timedelta
from uuid import UUID, uuid4

from companion.core.evals.cases import (
    EarlierLine,
    EvalConversationBeforeBreak,
    EvalCuriosity,
    EvalFormulation,
    EvalMemory,
    EvalMoveOutcome,
    EvalThread,
)
from companion.core.life_threads import name_keys
from companion.core.models import (
    CasualPlan,
    CasualPlanForm,
    Conversation,
    ConversationMessage,
    Curiosity,
    CuriosityAim,
    CuriosityChanges,
    CuriosityState,
    DaySummary,
    Formulation,
    FormulationChanges,
    FormulationStatus,
    LearningAim,
    LearningAimSource,
    LearningAimStatus,
    LifeThread,
    LifeThreadToSave,
    MemoryChanges,
    MemoryItem,
    MemorySource,
    MessageDirection,
    MessageKind,
    MoveOutcome,
    MoveOutcomeToSave,
    Pattern,
    PatternStatus,
    PatternToSave,
    UserPortrait,
)
from companion.core.move_outcomes import text_to_embed
from companion.core.ports import Embedder, Repositories
from companion.core.timing import users_today

MEMORY_ITEMS_DAYS_AGO = 30
PORTRAIT_DAYS_AGO = 1
CURIOSITIES_DAYS_AGO = 3
FORMULATIONS_DAYS_AGO = 5
TOLD_DAYS_AGO = 3
RAISED_IN_THIS_CONVERSATION_MINUTES_AGO = 2
MADE_UP_NEED = "Just chatting"


def open_conversation_with(
    repositories: Repositories,
    user_id: UUID,
    earlier: Sequence[EarlierLine],
    now: datetime,
) -> UUID | None:
    """Start an open Conversation holding some earlier messages.

    The messages are a minute apart and the last one a minute before `now`,
    so the next Message the User sends joins this Conversation.

    Args:
        repositories: Where Conversations are stored.
        user_id: The User's ID.
        earlier: The messages, oldest first.
        now: When the next Message will be sent.

    Returns:
        The Conversation's ID; None, with nothing saved, if there are no
        messages.
    """
    if not earlier:
        return None
    started_at = now - timedelta(minutes=len(earlier))
    conversation = Conversation(
        id=uuid4(),
        user_id=user_id,
        started_at=started_at,
        last_message_at=now - timedelta(minutes=1),
    )
    repositories.conversations.add(conversation)
    for number, line in enumerate(earlier):
        repositories.conversations.add_message(
            to_conversation_message(
                conversation.id, line, started_at + timedelta(minutes=number)
            )
        )
    return conversation.id


def to_conversation_message(
    conversation_id: UUID, line: EarlierLine, sent_at: datetime
) -> ConversationMessage:
    """Make a text message of a made-up Conversation.

    Args:
        conversation_id: The Conversation it is in.
        line: Who sent it and what it says.
        sent_at: When it was sent.

    Returns:
        The message.
    """
    return ConversationMessage(
        id=uuid4(),
        conversation_id=conversation_id,
        direction=(
            MessageDirection.INCOMING if line.from_person else MessageDirection.OUTGOING
        ),
        kind=MessageKind.TEXT,
        content=line.text,
        sent_at=sent_at,
    )


def add_conversation_before_break(
    repositories: Repositories,
    user_id: UUID,
    before_break: EvalConversationBeforeBreak,
    now: datetime,
) -> None:
    """Save a Conversation that ended hours ago, its last Casual Plan holding an aim.

    Its messages are a minute apart, the last one when it ended. The Reply
    Plan of the User's last message holds the aim, still being learned, so
    the case's first Casual Planner is shown it to pick back up. It is saved
    as processed, so the Conversation-end steps never run on it.

    Args:
        repositories: Where Conversations and Casual Plans are stored.
        user_id: The User's ID.
        before_break: The Conversation and its aim.
        now: When the case's first Message is sent.

    Raises:
        ValueError: If none of its messages is from the User.
    """
    ended_at = now - timedelta(hours=before_break.hours_ago)
    started_at = ended_at - timedelta(minutes=len(before_break.lines) - 1)
    conversation = Conversation(
        id=uuid4(),
        user_id=user_id,
        started_at=started_at,
        last_message_at=ended_at,
        ended_at=ended_at,
    )
    repositories.conversations.add(conversation)
    last_from_person: ConversationMessage | None = None
    for number, line in enumerate(before_break.lines):
        message = to_conversation_message(
            conversation.id, line, started_at + timedelta(minutes=number)
        )
        repositories.conversations.add_message(message)
        if line.from_person:
            last_from_person = message
    if last_from_person is None:
        raise ValueError("The Conversation before the break has no User message")
    aim = LearningAim(
        aim=before_break.aim,
        source=LearningAimSource.CONVERSATION,
        status=LearningAimStatus.LEARNING,
        learned_so_far=tuple(before_break.learned_so_far),
        still_missing=tuple(before_break.still_missing),
    )
    repositories.casual_plans.add(
        CasualPlan(
            id=uuid4(),
            user_id=user_id,
            conversation_id=conversation.id,
            message_id=last_from_person.id,
            form=CasualPlanForm(need=MADE_UP_NEED, learning_aim=aim),
            need=MADE_UP_NEED,
            asked_why=False,
            made_at=last_from_person.sent_at,
        )
    )
    repositories.user_memory.save_processed_conversation(
        conversation.id,
        ended_at,
        None,
        MemoryChanges(added=[], updated=[], removed_ids=[]),
    )


def give_made_up_memory(
    repositories: Repositories,
    embedder: Embedder,
    user_id: UUID,
    memory: EvalMemory,
    now: datetime,
    open_conversation_id: UUID | None,
    knowledge_version_ids: Mapping[str, UUID] | None = None,
) -> None:
    """Save a made-up User Memory for a User, as if it was learned earlier.

    Everything is saved through the repositories, with embeddings made the
    way the Companion makes them, so the reply path finds it as it would
    find real memory. Knowledge entries aren't saved here; the case
    publishes them in the knowledge base.

    Args:
        repositories: Where the User Memory is stored.
        embedder: Embeds the Summaries, Life Threads and Move Outcomes.
        user_id: The User's ID.
        memory: The made-up memory.
        now: When the case's first Message is sent.
        open_conversation_id: The open Conversation, for Threads already
            raised in it; None if there is none.
        knowledge_version_ids: The knowledge versions the case published,
            by entry name, for its Formulations to be pinned to.

    Raises:
        ValueError: If a Memory Item names a Memory Category that doesn't
            exist.
    """
    if memory.portrait:
        repositories.user_portraits.save(
            UserPortrait(
                user_id=user_id,
                text=memory.portrait,
                written_at=now - timedelta(days=PORTRAIT_DAYS_AGO),
            )
        )
    save_memory_items(repositories, user_id, memory.items, now)
    for summary in memory.summaries:
        written_at = now - timedelta(days=summary.days_ago)
        conversation_id = add_ended_conversation(repositories, user_id, written_at)
        [embedding] = embedder.embed_passages([summary.summary])
        repositories.user_memory.save_processed_conversation(
            conversation_id,
            written_at,
            DaySummary(
                id=uuid4(),
                user_id=user_id,
                day=users_today(None, written_at),
                summary=summary.summary,
                mood=summary.mood,
                written_at=written_at,
            ),
            MemoryChanges(added=[], updated=[], removed_ids=[]),
            summary_embedding=embedding,
        )
    repositories.life_threads.save_many(
        added=[
            to_thread_to_save(embedder, user_id, thread, now, open_conversation_id)
            for thread in memory.threads
        ],
        changed=[],
    )
    formulations = save_formulations(
        repositories,
        embedder,
        user_id,
        memory.formulations,
        knowledge_version_ids or {},
        now,
    )
    repositories.curiosities.save_changes(
        CuriosityChanges(
            added=[
                to_curiosity(
                    user_id, curiosity, now, open_conversation_id, formulations
                )
                for curiosity in memory.curiosities
            ],
            updated=[],
            reactions={},
        )
    )
    repositories.move_outcomes.add_many(
        to_move_outcomes_to_save(embedder, user_id, memory.move_outcomes, now)
    )


def add_ended_conversation(
    repositories: Repositories, user_id: UUID, at: datetime
) -> UUID:
    """Add an ended Conversation from the past, for memory learned in it.

    Args:
        repositories: Where Conversations are stored.
        user_id: The User's ID.
        at: When it happened.

    Returns:
        Its ID.
    """
    conversation = Conversation(
        id=uuid4(),
        user_id=user_id,
        started_at=at,
        last_message_at=at,
        ended_at=at,
    )
    repositories.conversations.add(conversation)
    return conversation.id


def save_memory_items(
    repositories: Repositories,
    user_id: UUID,
    items: dict[str, list[str]],
    now: datetime,
) -> None:
    """Save Memory Items as if they were learned in a Conversation a while ago.

    Args:
        repositories: Where Memory Items are stored.
        user_id: The User's ID.
        items: The items' contents by Memory Category name.
        now: When the case's first Message is sent.

    Raises:
        ValueError: If a Memory Category name doesn't exist.
    """
    if not items:
        return
    categories = {
        category.name: category.id
        for category in repositories.memory_categories.list_all()
    }
    unknown = [name for name in items if name not in categories]
    if unknown:
        raise ValueError(f"No such Memory Category: {', '.join(unknown)}")
    learned_at = now - timedelta(days=MEMORY_ITEMS_DAYS_AGO)
    conversation_id = add_ended_conversation(repositories, user_id, learned_at)
    added = [
        MemoryItem(
            id=uuid4(),
            user_id=user_id,
            category_id=categories[name],
            content=content,
            source=MemorySource.CONVERSATION,
            source_conversation_id=conversation_id,
            created_at=learned_at,
            updated_at=learned_at,
        )
        for name, contents in items.items()
        for content in contents
    ]
    repositories.user_memory.save_processed_conversation(
        conversation_id,
        learned_at,
        None,
        MemoryChanges(added=added, updated=[], removed_ids=[]),
    )


def to_thread_to_save(
    embedder: Embedder,
    user_id: UUID,
    thread: EvalThread,
    now: datetime,
    open_conversation_id: UUID | None,
) -> LifeThreadToSave:
    """Make a Life Thread to save, with its name keys and embedding.

    It is embedded as the Thread keeper embeds Threads: its title, then its
    story.

    Args:
        embedder: Embeds its title and story.
        user_id: The User's ID.
        thread: The made-up Thread.
        now: When the case's first Message is sent.
        open_conversation_id: The open Conversation, if it was raised there.

    Returns:
        The Thread to save.
    """
    updated_at = now - timedelta(days=thread.updated_days_ago)
    last_raised_at = None
    last_raised_conversation_id = None
    if thread.raised_in_this_conversation:
        last_raised_at = now - timedelta(
            minutes=RAISED_IN_THIS_CONVERSATION_MINUTES_AGO
        )
        last_raised_conversation_id = open_conversation_id
    elif thread.raised_days_ago is not None:
        last_raised_at = now - timedelta(days=thread.raised_days_ago)
    [embedding] = embedder.embed_passages([f"{thread.title}. {thread.story}"])
    return LifeThreadToSave(
        thread=LifeThread(
            id=uuid4(),
            user_id=user_id,
            title=thread.title,
            story=thread.story,
            people=tuple(thread.people),
            is_open=thread.is_open,
            started_at=updated_at,
            updated_at=updated_at,
            last_raised_at=last_raised_at,
            last_raised_conversation_id=last_raised_conversation_id,
            last_reaction=thread.reaction,
        ),
        name_keys=name_keys(thread.people),
        embedding=embedding,
    )


def to_move_outcomes_to_save(
    embedder: Embedder,
    user_id: UUID,
    outcomes: Sequence[EvalMoveOutcome],
    now: datetime,
) -> list[MoveOutcomeToSave]:
    """Make Move Outcomes to save, embedded as the keeping step embeds them.

    Args:
        embedder: Embeds each one's situation and feeling, all in one call.
        user_id: The User's ID.
        outcomes: The made-up Move Outcomes.
        now: When the case's first Message is sent.

    Returns:
        The Move Outcomes to save; none if there are none.
    """
    if not outcomes:
        return []
    move_outcomes = [
        MoveOutcome(
            id=uuid4(),
            user_id=user_id,
            move=outcome.move,
            role=outcome.role,
            situation=outcome.situation,
            feeling=outcome.feeling,
            result=outcome.result,
            why=outcome.why,
            made_at=now - timedelta(days=outcome.days_ago),
        )
        for outcome in outcomes
    ]
    embeddings = embedder.embed_passages(
        [text_to_embed(outcome) for outcome in move_outcomes]
    )
    return [
        MoveOutcomeToSave(outcome=outcome, embedding=embedding)
        for outcome, embedding in zip(move_outcomes, embeddings, strict=True)
    ]


def save_formulations(
    repositories: Repositories,
    embedder: Embedder,
    user_id: UUID,
    made_up: Sequence[EvalFormulation],
    knowledge_version_ids: Mapping[str, UUID],
    now: datetime,
) -> list[Formulation]:
    """Save the case's Formulations, each with an Emerging Pattern it explains.

    Args:
        repositories: Where Patterns and Formulations are stored.
        embedder: Embeds each Pattern.
        user_id: The User's ID.
        made_up: The made-up Formulations.
        knowledge_version_ids: The knowledge versions published, by name.
        now: When the case's first Message is sent.

    Returns:
        The saved Formulations, in the case's order: one told is Exploring,
        shared `TOLD_DAYS_AGO` days before `now`; the rest are
        Hypothesised.
    """
    written_at = now - timedelta(days=FORMULATIONS_DAYS_AGO)
    patterns: list[PatternToSave] = []
    formulations: list[Formulation] = []
    for formulation in made_up:
        pattern = Pattern(
            id=uuid4(),
            user_id=user_id,
            name=formulation.pattern,
            description=formulation.pattern,
            situation=formulation.pattern,
            response=formulation.pattern,
            status=PatternStatus.EMERGING,
            first_observed_at=written_at,
            last_observed_at=written_at,
            created_at=written_at,
            updated_at=written_at,
        )
        [embedding] = embedder.embed_passages([formulation.pattern])
        patterns.append(PatternToSave(pattern=pattern, embedding=embedding))
        formulations.append(
            Formulation(
                id=uuid4(),
                user_id=user_id,
                pattern_id=pattern.id,
                observation_id=None,
                knowledge_version_id=knowledge_version_ids[formulation.knowledge],
                hypothesis=formulation.hypothesis,
                reasoning="Made up for the Eval case.",
                missing_evidence=(),
                exploration_questions=(),
                status=(
                    FormulationStatus.EXPLORING
                    if formulation.told
                    else FormulationStatus.HYPOTHESISED
                ),
                created_at=written_at,
                updated_at=written_at,
                shared_at=(
                    now - timedelta(days=TOLD_DAYS_AGO) if formulation.told else None
                ),
            )
        )
    if patterns:
        repositories.patterns.save_changes(patterns, [])
        repositories.formulations.save_changes(
            FormulationChanges(added=tuple(formulations))
        )
    return formulations


def to_curiosity(
    user_id: UUID,
    curiosity: EvalCuriosity,
    now: datetime,
    open_conversation_id: UUID | None = None,
    formulations: Sequence[Formulation] = (),
) -> Curiosity:
    """Make a Curiosity to save: waiting, or raised in the open Conversation.

    Args:
        user_id: The User's ID.
        curiosity: The made-up Curiosity.
        now: When the case's first Message is sent.
        open_conversation_id: The open Conversation, for one already raised
            there.
        formulations: The case's saved Formulations, in order, for one
            that shares or explores a Formulation.

    Returns:
        The Curiosity, written `CURIOSITIES_DAYS_AGO` days before `now`;
        one raised in this Conversation was raised a few minutes before
        `now`, with how the person has taken it so far. One naming a
        Formulation shares it when it wasn't told and explores it when it
        was.
    """
    formulation = (
        formulations[curiosity.formulation - 1]
        if curiosity.formulation is not None
        else None
    )
    raised_here = (
        curiosity.raised_in_this_conversation and open_conversation_id is not None
    )
    not_before = (
        None
        if curiosity.not_before_days_ago is None
        else (now - timedelta(days=curiosity.not_before_days_ago)).date()
    )
    return Curiosity(
        id=uuid4(),
        user_id=user_id,
        question=curiosity.question,
        why=curiosity.why,
        not_before=not_before,
        sensitivity=curiosity.sensitivity,
        state=CuriosityState.RAISED if raised_here else CuriosityState.WAITING,
        aim=curiosity_aim(curiosity, formulation),
        guess=curiosity.guess,
        how_sure=curiosity.how_sure,
        created_at=now - timedelta(days=CURIOSITIES_DAYS_AGO),
        goal=curiosity.goal,
        guess_kind=curiosity.guess_kind,
        raised_at=(
            now - timedelta(minutes=RAISED_IN_THIS_CONVERSATION_MINUTES_AGO)
            if raised_here
            else None
        ),
        raised_conversation_id=open_conversation_id if raised_here else None,
        reaction=curiosity.reaction if raised_here else None,
        not_after=(
            None
            if curiosity.last_day_days_ahead is None
            else (now + timedelta(days=curiosity.last_day_days_ahead)).date()
        ),
        formulation_id=formulation.id if formulation is not None else None,
        knowledge_version_id=(
            formulation.knowledge_version_id if formulation is not None else None
        ),
    )


def curiosity_aim(
    curiosity: EvalCuriosity, formulation: Formulation | None
) -> CuriosityAim:
    """Give a made-up Curiosity its aim.

    Args:
        curiosity: The made-up Curiosity.
        formulation: The Formulation it names; None for none.

    Returns:
        Share a Formulation not told yet, explore one told, check a guess,
        or else look back.
    """
    if formulation is not None:
        return (
            CuriosityAim.SHARE_FORMULATION
            if formulation.status == FormulationStatus.HYPOTHESISED
            else CuriosityAim.EXPLORE_FORMULATION
        )
    return CuriosityAim.GUESS if curiosity.guess else CuriosityAim.LOOK_BACK
