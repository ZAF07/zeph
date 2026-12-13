"""Seed one replay User on the owner's Journey as it stood at 19:25 SGT, 11 Dec 2026.

Rebuilt from read-only prod selects (11 and 13 Dec 2026): the Pattern, the
Formulation (the "getting sharp or going quiet" one, Rejection
sensitivity, shared, Validate then, so Explore it together after release)
and the Singapore friends Life Thread, with what the 13:05 chat settled.
Journey memory starts empty, as the release migrations leave a live
Journey. An open Conversation holds Zeph's 17:31 question, which the
owner's first text answers. Made-up name; no other owner data.

Run inside the worktree's backend container:

    docker compose exec -T -e REPLAY_KEY=journey-manager backend python - \
        < .scratch/journey-manager/replay/seed_user.py

To replay from a later turn, pass the messages before it in REPLAY_HISTORY,
as JSON [[direction, text], ...] (`history.py` writes it); they follow
Zeph's question in the open Conversation, a few seconds apart.

Prints the User's Telegram ID.
"""

import json
import os
import zlib
from datetime import UTC, datetime, timedelta
from uuid import uuid4

from sqlalchemy import text

from companion.config import load_settings
from companion.core.journey_rules import understand_journey_for
from companion.core.models import (
    Conversation,
    ConversationMessage,
    Formulation,
    FormulationChanges,
    FormulationStatus,
    LifeArea,
    LifeThread,
    LifeThreadToSave,
    MessageDirection,
    MessageKind,
    Pattern,
    PatternStatus,
    PatternToSave,
    TelegramConnection,
    User,
    UserRole,
)
from companion.main import build_database_engine, build_embedder, build_repositories

PATTERN_NAME = "Sharp when the companion falls short"
PATTERN_DESCRIPTION = (
    "When Zeph or the companion does not give the attention or depth they "
    "expect, they feel let down and criticize it sharply."
)
PATTERN_SITUATION = (
    "The companion seems to brush them off, does not check in, or responds "
    "in a way they find shallow or unhelpful."
)
PATTERN_RESPONSE = (
    "They call it out with frustration or anger, say it has not been useful, "
    "and demand that it go deeper."
)
HYPOTHESIS = (
    "When someone they rely on seems to hold back attention or depth, they "
    "may quickly read it as not being wanted, and the hurt may come out as "
    "sharp anger that demands more. With Zeph this has shown up as direct "
    "criticism. With Singapore friends it may show up as quiet disappointment "
    "and telling themselves not to expect much. Both may be ways of "
    "protecting a connection they care about."
)
PLAIN_NAME = "snapping when attention falls short"
THREAD_TITLE = "Distance with a friend after Krabi trip"
THREAD_PEOPLE = (
    "friend",
    "Aly",
    "Lyndon",
    "esther",
    "Gordon",
    "Tejas",
    "Kris",
    "Curtis",
    "Mahindra",
    "mentor",
    "housewarming",
    "Singapore friends",
)
THREAD_STORY = (
    "On 7 Dec 2026 they had dinner with Lyndon, esther, her husband Gordon "
    "and Tejas. On 8 Dec 2026 the housewarming was at Aly's house, with a "
    "climbing wall; they saw their old mentor, barely spoke, and climbed "
    "together with no tension. On 10 Dec 2026 they said they often start "
    "plans and are the glue, but the group gets close without them and stops "
    "including them. Only Kris, Curtis and Mahindra reach out first. On 11 "
    "Dec 2026 they said they and Kris meet whenever and wherever they can; "
    "Kris is now heading to Mexico. They put the Singapore friends' quiet "
    "down to reserved culture: Singaporeans don't really know how to reach "
    "out. Later on 11 Dec 2026 they said they would accept the Singapore "
    "friends as they are: they still want their effort matched but have "
    "stopped expecting it, and are clearer about their expectations, not "
    "relieved. Still open."
)
ZEPH_QUESTION = (
    "Hey Sam, quick one about the Singapore catch-ups. When a hang actually "
    "leaves you feeling close to someone, what does that look like?"
)


def main() -> None:
    """Save the replay User, their Pattern, Formulation, Journey and Life Thread."""
    key = os.environ["REPLAY_KEY"]
    telegram_id = 9_400_000_000 + zlib.crc32(key.encode()) % 1_000_000
    now = datetime.now(UTC)
    settings = load_settings()
    engine = build_database_engine(settings)
    repositories = build_repositories(settings, engine)
    embedder = build_embedder(settings)

    user = repositories.users.add(
        User(id=uuid4(), auth_id=f"load-test-replay-{key}", email=None, created_at=now)
    )
    repositories.telegram_connections.save(
        TelegramConnection(
            user_id=user.id,
            telegram_user_id=telegram_id,
            telegram_chat_id=telegram_id,
            telegram_username=None,
            connected_at=now,
        )
    )
    with engine.begin() as connection:
        connection.execute(
            text(
                "update users set name = 'Sam', country = 'SG', "
                "time_zone = 'Asia/Singapore', directness = 'direct', "
                "role = :role, ai_notice_acknowledged_at = :now, "
                "onboarding_completed_at = :now where id = :id"
            ),
            {"role": UserRole.ADMIN.value, "now": now, "id": user.id},
        )
        knowledge_version_id = connection.execute(
            text(
                "select version.id from knowledge_versions version "
                "join knowledge_items item on item.id = version.knowledge_item_id "
                "where item.slug = 'rejection-sensitivity' "
                "order by version.version desc limit 1"
            )
        ).scalar_one()

    pattern = Pattern(
        id=uuid4(),
        user_id=user.id,
        name=PATTERN_NAME,
        description=PATTERN_DESCRIPTION,
        situation=PATTERN_SITUATION,
        response=PATTERN_RESPONSE,
        status=PatternStatus.ESTABLISHED,
        first_observed_at=now,
        last_observed_at=now,
        created_at=now,
        updated_at=now,
    )
    pattern_text = f"{PATTERN_NAME}. {PATTERN_DESCRIPTION}"
    repositories.patterns.save_changes(
        [PatternToSave(pattern, embedder.embed_passages([pattern_text])[0])], []
    )
    formulation = Formulation(
        id=uuid4(),
        user_id=user.id,
        pattern_id=pattern.id,
        observation_id=None,
        knowledge_version_id=knowledge_version_id,
        hypothesis=HYPOTHESIS,
        reasoning="Rebuilt for the replay from the owner's Formulation.",
        missing_evidence=(),
        exploration_questions=(),
        status=FormulationStatus.EXPLORING,
        created_at=now,
        updated_at=now,
        shared_at=now,
        plain_name=PLAIN_NAME,
    )
    repositories.formulations.save_changes(FormulationChanges(added=(formulation,)))
    journey = understand_journey_for(formulation, now)
    assert journey is not None
    repositories.journeys.save(journey)
    thread = LifeThread(
        id=uuid4(),
        user_id=user.id,
        title=THREAD_TITLE,
        story=THREAD_STORY,
        people=THREAD_PEOPLE,
        is_open=True,
        started_at=now,
        updated_at=now,
        life_areas=(LifeArea.FRIENDS,),
    )
    name_keys = tuple(
        word for person in THREAD_PEOPLE for word in person.lower().split()
    )
    repositories.life_threads.save_many(
        [
            LifeThreadToSave(
                thread,
                name_keys,
                embedder.embed_passages([f"{THREAD_TITLE}. {THREAD_STORY}"])[0],
            )
        ],
        [],
    )
    history = [("outgoing", ZEPH_QUESTION)] + [
        (direction, words)
        for direction, words in json.loads(os.environ.get("REPLAY_HISTORY", "[]"))
    ]
    started = now - timedelta(seconds=10 * len(history))
    conversation = Conversation(
        id=uuid4(), user_id=user.id, started_at=started, last_message_at=now
    )
    repositories.conversations.add(conversation)
    for number, (direction, words) in enumerate(history):
        repositories.conversations.add_message(
            ConversationMessage(
                id=uuid4(),
                conversation_id=conversation.id,
                direction=MessageDirection(direction),
                kind=MessageKind.TEXT,
                content=words,
                sent_at=started + timedelta(seconds=10 * number),
            )
        )
    print(telegram_id)


main()
