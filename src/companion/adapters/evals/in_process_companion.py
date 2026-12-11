from collections.abc import Callable, Sequence
from datetime import UTC, datetime, timedelta
from pathlib import Path, PurePosixPath
from typing import Any, Protocol
from uuid import UUID, uuid4

from fastapi.testclient import TestClient
from sqlalchemy import Engine, text

from companion.adapters.evals.logged_failures import logged_failures
from companion.adapters.evals.stand_ins import (
    CannedWebSearch,
    CountingChatModel,
    CountingPhotoViewer,
    EvalAccounts,
    InlineUserWorkQueue,
    ManualScheduler,
    ManualTimer,
    RecordingChatChannel,
    RunningClock,
    TokenCounter,
)
from companion.adapters.postgres.approved_knowledge import load_approved_knowledge
from companion.adapters.postgres.eval_repositories import (
    PostgresEvalCaseRepository,
    PostgresEvalImageRepository,
    PostgresEvalRunRepository,
    PostgresJudgeSettingsRepository,
)
from companion.adapters.postgres.knowledge_base_seed import (
    VersionStatus,
    add_knowledge_version,
    search_text,
    slug_for,
)
from companion.adapters.postgres.repositories import build_postgres_repositories
from companion.app import AppDependencies, create_app
from companion.core.act_planner import act_moves, ask_act_stage_planner_model
from companion.core.check_ins import ask_check_in_model
from companion.core.conversation_director import ask_director_model
from companion.core.curiosities import ask_curiosity_keeping_model
from companion.core.evals.cases import EvalKnowledgeEntry, EvalWebResult
from companion.core.evals.models import EvalImage, ModelTokens, Replies
from companion.core.evals.ports import EvalSetupError
from companion.core.formulations import FormulationKeeper
from companion.core.journey_judging import JourneyJudge
from companion.core.journeys import StageJourneyMaker
from companion.core.knowledge_cards import KnowledgeCards
from companion.core.knowledge_fit_check import (
    ask_knowledge_fit_check_model,
    describe_for_fit_check,
    picked_entries,
)
from companion.core.model_call_log import ModelCallLog, start_trace
from companion.core.models import (
    KnowledgeLinkKind,
    Move,
    Observation,
    PhotoImage,
    TraceKind,
    UserSnapshot,
)
from companion.core.move_outcomes import MoveOutcomeKeeper
from companion.core.observations import ObservationKeeper
from companion.core.past_day import PastDayTool
from companion.core.patterns import PatternKeeper
from companion.core.platform_settings import (
    CONVERSATION_QUIET_GAP,
    UNDERSTAND_STAGE_MOVES,
)
from companion.core.ports import ChatModel, Embedder, PhotoViewer, Repositories
from companion.core.post_conversation import DayMemoryWriter
from companion.core.recognition import Recognition
from companion.core.reflect_planner import (
    ask_reflect_stage_planner_model,
    reflect_moves,
)
from companion.core.stage_planner import (
    stage_moves,
)
from companion.core.step_check import ask_step_check_model
from companion.core.understand_planner import ask_understand_stage_planner_model
from companion.core.usage import UsageLimiter, UsageRecordingChatModel
from companion.core.user_snapshot import UserSnapshotLoader

APPROVED_KNOWLEDGE_DIR = (
    Path(__file__).resolve().parents[2] / "seed" / "approved_knowledge"
)

WEBHOOK_SECRET = "eval-webhook-secret"
BOT_USERNAME = "zeph_eval_bot"
DASHBOARD_URL = "http://dashboard.eval"
ADMIN_AUTH_ID = "eval-admin"
ADMIN_EMAIL = "eval-admin@example.com"
USER_AUTH_ID = "user_maya"
USER_EMAIL = "user_maya@example.com"
TELEGRAM_USER_ID = 5551001
TELEGRAM_USERNAME = "maya_l"
ONBOARDING_WITH_CHECK_INS = {
    "name": "Maya",
    "ai_notice_acknowledged": True,
    "onboarding_reasons": ["Being more present", "Relationships"],
    "onboarding_note": "New job, running on autopilot.",
    "country": "SG",
    "time_zone": "Asia/Singapore",
    "check_ins_enabled": True,
    "check_in_frequency": "most_days",
}


def telegram_message_update(content: dict[str, Any]) -> dict[str, Any]:
    """Build a Telegram webhook update for a private message from the User.

    Args:
        content: The message's content, e.g. `{"text": "hey"}`.

    Returns:
        The update.
    """
    return {
        "update_id": 1,
        "message": {
            "message_id": 10,
            "date": 1762851600,
            "from": {
                "id": TELEGRAM_USER_ID,
                "is_bot": False,
                "username": TELEGRAM_USERNAME,
            },
            "chat": {"id": TELEGRAM_USER_ID, "type": "private"},
            **content,
        },
    }


def telegram_photo_content(file_unique_id: str, caption: str) -> dict[str, Any]:
    """Build a photo message's content, in a small and a large size.

    Args:
        file_unique_id: The photo's unique file ID.
        caption: Its caption; "" for none.

    Returns:
        The content.
    """
    content: dict[str, Any] = {
        "photo": [
            {
                "file_id": f"small-{file_unique_id}",
                "file_unique_id": f"small-{file_unique_id}",
                "width": 90,
                "height": 60,
            },
            {
                "file_id": f"file-{file_unique_id}",
                "file_unique_id": file_unique_id,
                "width": 1280,
                "height": 853,
            },
        ]
    }
    if caption:
        content["caption"] = caption
    return content


class AppResponse(Protocol):
    """A response from the app, as its in-process client gives it."""

    @property
    def status_code(self) -> int:
        """The HTTP status code."""
        ...

    @property
    def text(self) -> str:
        """The body as text."""
        ...

    @property
    def content(self) -> bytes:
        """The body."""
        ...

    def json(self) -> Any:
        """Read the body as JSON."""
        ...


def require_status(response: AppResponse, expected: int, step: str) -> Any:
    """Check the app agreed to a setup step and read its answer.

    Args:
        response: The app's response.
        expected: The status code it should answer with.
        step: What was asked, for the error message.

    Returns:
        The response's JSON body; None if it has none.

    Raises:
        EvalSetupError: If the app answered with another status code.
    """
    if response.status_code != expected:
        raise EvalSetupError(
            f"{step} failed: {response.status_code} {response.text[:500]}"
        )
    return response.json() if response.content else None


class InProcessCompanion:
    """The whole app built on the Eval database, driven through its own API.

    Messages go through the real Telegram webhook, with the recording chat
    channel, no web search, a scheduler that ticks only when asked and a
    clock that runs with real time. The Model Call Log keeps full content, as
    in every Eval run.
    """

    def __init__(
        self,
        engine: Engine,
        chat_model: ChatModel,
        photo_viewer: PhotoViewer,
        embedder: Embedder,
        images: Sequence[EvalImage],
    ) -> None:
        """Build and start the app on the Eval database.

        Args:
            engine: The Eval database.
            chat_model: The real chat model.
            photo_viewer: The real photo viewer.
            embedder: The real embedder.
            images: The test images the case sends.
        """
        self._engine = engine
        self._embedder = embedder
        self._images = {image.name: image for image in images}
        self._counter = TokenCounter()
        self._chat_model = CountingChatModel(chat_model, self._counter)
        self._judge_chat_model = CountingChatModel(chat_model, self._counter)
        self._photo_viewer = CountingPhotoViewer(photo_viewer, self._counter)
        self._chat_channel = RecordingChatChannel()
        self._web_search = CannedWebSearch()
        self._accounts = EvalAccounts()
        self._timer = ManualTimer()
        self._scheduler = ManualScheduler()
        self._clock = RunningClock(datetime.now(UTC))
        self._repositories = build_postgres_repositories(engine)
        self._user_id: UUID | None = None
        dependencies = AppDependencies(
            repositories=self._repositories,
            eval_runs=PostgresEvalRunRepository(engine),
            eval_cases=PostgresEvalCaseRepository(engine),
            eval_images=PostgresEvalImageRepository(engine),
            judge_settings=PostgresJudgeSettingsRepository(engine),
            chat_channel=self._chat_channel,
            chat_model=self._chat_model,
            photo_viewer=self._photo_viewer,
            auth_verifier=self._accounts,
            auth_accounts=self._accounts,
            embedder=embedder,
            web_search=self._web_search,
            clock=self._clock,
            scheduler=self._scheduler,
            timer=self._timer,
            work_queue=InlineUserWorkQueue(),
            telegram_webhook_secret=WEBHOOK_SECRET,
            telegram_bot_username=BOT_USERNAME,
            dashboard_url=DASHBOARD_URL,
            initial_admin_emails=frozenset({ADMIN_EMAIL}),
            model_call_content_for_everyone=True,
        )
        self._client = TestClient(create_app(dependencies))
        self._client.__enter__()

    @property
    def repositories(self) -> Repositories:
        """The Eval database's repositories, to set up and read data."""
        return self._repositories

    @property
    def embedder(self) -> Embedder:
        """Embeds made-up memory the way the Companion does."""
        return self._embedder

    @property
    def judge_chat_model(self) -> ChatModel:
        """The chat model the Judge asks, counted with the app's tokens."""
        return self._judge_chat_model

    def tokens_used(self) -> tuple[int, int]:
        """Add up the tokens the LLM read and wrote since the case started.

        Returns:
            Tokens in and tokens out, the app's and the Judge's.
        """
        return self._counter.tokens_in, self._counter.tokens_out

    def tokens_by_model(self) -> dict[str, ModelTokens]:
        """Add up the same tokens by the model that used them.

        Returns:
            Each model's tokens, the app's and the Judge's.
        """
        return dict(self._counter.by_model)

    def called_tools(self) -> list[str]:
        """List the tools the reply model called since the case started.

        Returns:
            Their names, in order.
        """
        return list(self._chat_model.called_tools)

    def clear_called_tools(self) -> None:
        """Forget the tools called so far."""
        self._chat_model.called_tools.clear()

    def now(self) -> datetime:
        """Tell the app's time.

        Returns:
            The current time, as the app sees it.
        """
        return self._clock.now()

    def move_clock(self, by: timedelta) -> None:
        """Move the app's clock on, or back for a negative amount.

        Args:
            by: How far to move it.
        """
        self._clock.move(by)

    def connect_user(
        self, check_ins: bool = False, onboarding_reasons: bool = True
    ) -> UUID:
        """Sign up the made-up User, onboard them and connect their Telegram.

        Only the onboarding times are set, so the User has no name, answers
        or Memory Items, unless they answer onboarding with Check-ins on.

        Args:
            check_ins: Whether they answer onboarding with Check-ins on
                "most days" in Singapore.
            onboarding_reasons: Whether that onboarding says what brings
                them here, which saves Memory Items.

        Returns:
            The User's ID.
        """
        headers = self._user_headers()
        me = require_status(
            self._client.get("/api/me", headers=headers), 200, "Signing up"
        )
        user_id = UUID(me["id"])
        with self._engine.begin() as connection:
            connection.execute(
                text(
                    "UPDATE users SET onboarding_completed_at = now(), "
                    "ai_notice_acknowledged_at = now() WHERE id = :user_id"
                ),
                {"user_id": user_id},
            )
        token = require_status(
            self._client.post("/api/telegram-connection/tokens", headers=headers),
            201,
            "Asking for a connection token",
        )["token"]
        self.send_text(f"/start {token}")
        if check_ins:
            require_status(
                self._client.put(
                    "/api/onboarding",
                    json=(
                        ONBOARDING_WITH_CHECK_INS
                        if onboarding_reasons
                        else {
                            **ONBOARDING_WITH_CHECK_INS,
                            "onboarding_reasons": [],
                            "onboarding_note": None,
                        }
                    ),
                    headers=headers,
                ),
                200,
                "Onboarding with Check-ins",
            )
        self._user_id = user_id
        return user_id

    def send_text(self, text: str) -> Replies:
        """Send a text from the User and wait for the reply.

        Args:
            text: What they send.

        Returns:
            What the Companion sent back.
        """
        return self._send(telegram_message_update({"text": text}))

    def send_photo(self, image_name: str, caption: str) -> Replies:
        """Send one of the case's test images from the User as a photo.

        Args:
            image_name: The test image's name.
            caption: The photo's caption; "" for none.

        Returns:
            What the Companion sent back.

        Raises:
            EvalSetupError: If the case has no image by that name.
        """
        image = self._images.get(image_name)
        if image is None:
            raise EvalSetupError(f"The image {image_name} isn't stored")
        stem = PurePosixPath(image_name).stem
        self._chat_channel.photos[f"file-{stem}"] = PhotoImage(
            content=image.content, media_type=image.media_type
        )
        content = telegram_photo_content(stem, caption)
        return self._send(telegram_message_update(content))

    def memory_item_contents(self) -> list[str]:
        """List the contents of the User's Memory Items, as the Dashboard does.

        Returns:
            The contents, whatever their category.
        """
        groups = require_status(
            self._client.get("/api/memory-items", headers=self._user_headers()),
            200,
            "Listing Memory Items",
        )["groups"]
        return [str(item["content"]) for group in groups for item in group["items"]]

    def turn_photo_viewing_off(self) -> None:
        """Turn Photo Viewing off for the User."""
        require_status(
            self._client.patch(
                "/api/me",
                json={"photo_viewing_enabled": False},
                headers=self._user_headers(),
            ),
            200,
            "Turning Photo Viewing off",
        )

    def turn_web_search_off(self) -> None:
        """Turn Web Search off for the User, as an Admin would.

        Raises:
            EvalSetupError: If the User isn't connected yet.
        """
        if self._user_id is None:
            raise EvalSetupError("Connect the User before turning Web Search off")
        require_status(
            self._client.put(
                f"/api/admin/users/{self._user_id}/features/web_search",
                json={"switch": "off"},
                headers=self._admin_headers(),
            ),
            200,
            "Turning Web Search off",
        )

    def set_web_results(self, pages: Sequence[EvalWebResult]) -> None:
        """Set the made-up pages every web search finds.

        Args:
            pages: The pages; none means searches find nothing.
        """
        self._web_search.pages = list(pages)

    def add_shared_photo(self, file_id: str, description: str, note: str) -> None:
        """Keep a Shared Photo for the User, as memory processing would.

        Args:
            file_id: The photo's file ID.
            description: What it shows.
            note: Why it matters to them.

        Raises:
            EvalSetupError: If the User isn't connected yet.
        """
        if self._user_id is None:
            raise EvalSetupError("Connect the User before adding Shared Photos")
        with self._engine.begin() as connection:
            connection.execute(
                text(
                    "INSERT INTO shared_photos (id, user_id, file_id, file_unique_id, "
                    "description, note, caption, sent_at) VALUES (:id, :user_id, "
                    ":file_id, :file_id, :description, :note, '', :sent_at)"
                ),
                {
                    "id": uuid4(),
                    "user_id": self._user_id,
                    "file_id": file_id,
                    "description": description,
                    "note": note,
                    "sent_at": self._clock.now() - timedelta(days=5),
                },
            )

    def safeguard_risk_types(self) -> list[str]:
        """List the risk types of the Safeguard Events, newest first.

        Returns:
            One risk type per event.
        """
        events = require_status(
            self._client.get(
                "/api/admin/safeguard-events", headers=self._admin_headers()
            ),
            200,
            "Listing Safeguard Events",
        )["events"]
        return [str(event["risk_type"]) for event in events]

    def publish_knowledge(self, entry: EvalKnowledgeEntry) -> UUID:
        """Publish a knowledge entry as the next version of its item.

        The item is made from the entry's name if it isn't there yet; its
        published version, if any, is retired.

        Args:
            entry: The knowledge entry.

        Returns:
            The published knowledge version's ID.
        """
        return self._add_knowledge_version(entry, VersionStatus.PUBLISHED)

    def link_knowledge(
        self, from_name: str, to_name: str, kind: KnowledgeLinkKind
    ) -> None:
        """Link one published knowledge item to another, e.g. a practice it targets.

        Args:
            from_name: The name of the item the link is from (a concept or
                practice).
            to_name: The name of the construct or mechanism it links to.
            kind: `pairs_with` or `targets`.
        """
        with self._engine.begin() as connection:
            connection.execute(
                text(
                    "INSERT INTO knowledge_links (from_item_id, to_item_id, kind) "
                    "SELECT f.id, t.id, :kind FROM knowledge_items f, "
                    "knowledge_items t WHERE f.slug = :from_slug "
                    "AND t.slug = :to_slug"
                ),
                {
                    "kind": kind.value,
                    "from_slug": slug_for(from_name),
                    "to_slug": slug_for(to_name),
                },
            )

    def add_draft_knowledge(self, entry: EvalKnowledgeEntry) -> None:
        """Add a knowledge entry as the next version of its item, as a draft.

        Args:
            entry: The knowledge entry.
        """
        self._add_knowledge_version(entry, VersionStatus.DRAFT)

    def _add_knowledge_version(
        self, entry: EvalKnowledgeEntry, status: VersionStatus
    ) -> UUID:
        """Embed a knowledge entry and add it as the next version of its item.

        Args:
            entry: The knowledge entry.
            status: Whether it goes in as a draft or published.

        Returns:
            The new knowledge version's ID.
        """
        version = {
            "name": entry.name,
            "definition": entry.definition,
            "explanation": entry.explanation,
            "mechanism": entry.mechanism,
            "indicators": list(entry.indicators),
            "limitations": [],
            "type": entry.type,
            "steps": [
                {"do": step, "how_long": "", "notice": ""} for step in entry.steps
            ],
            "not_when": [{"situation": item, "why": ""} for item in entry.not_when],
        }
        [embedding] = self._embedder.embed_passages([search_text(version)])
        return add_knowledge_version(
            self._engine, version, embedding, status, self._clock
        )

    def keep_move_outcomes(self, conversation_id: UUID) -> None:
        """Run the Conversation-end Move Outcome keeping step on a Conversation.

        It is built the way the app builds it for the quiet gap, with the
        Model Call Log keeping full content, and runs in its own
        Conversation-end trace.

        Args:
            conversation_id: The made-up User's finished Conversation.

        Raises:
            EvalSetupError: If no User is connected.
        """
        snapshot = self._conversation_end_snapshot()
        keeper = MoveOutcomeKeeper(
            self._repositories,
            self._logged_chat_model(),
            self._embedder,
            self._clock,
        )
        keeper.keep_from(
            snapshot,
            conversation_id,
            self._repositories.conversations.list_messages(conversation_id),
        )

    def end_conversation(self) -> list[str]:
        """Let the made-up User's Conversation go quiet and run the scheduled work.

        The clock moves on by the Conversation quiet gap, then the work the
        scheduler runs on every tick runs once, as in the live app: the
        Conversation ends and every Conversation-end step runs on it.

        Returns:
            Each failure the app logged during that work, such as a
            Conversation-end step that failed and was skipped.

        Raises:
            EvalSetupError: If no User is connected, they have no
                Conversation, or it wasn't ended and processed; it then
                names the failures logged.
        """
        if self._user_id is None:
            raise EvalSetupError("Connect the made-up User first")
        conversations = self._repositories.conversations
        settings = self._repositories.platform_settings.load()
        self._clock.move(settings.get(CONVERSATION_QUIET_GAP))
        with logged_failures() as failures:
            self._scheduler.run_tick()
        conversation = conversations.get_latest_for_user(self._user_id)
        if conversation is None:
            raise EvalSetupError("The made-up User has no Conversation")
        if conversation.ended_at is None or any(
            unprocessed.id == conversation.id
            for unprocessed in conversations.list_ended_unprocessed()
        ):
            raise EvalSetupError(
                "; ".join(["The Conversation-end steps didn't finish", *failures])
            )
        return failures

    def write_day_summary(self) -> None:
        """Run the Conversation-end Day Summary step alone, on the latest Conversation.

        It is built the way the app builds it for the quiet gap, with the
        Model Call Log keeping full content, and runs in its own
        Conversation-end trace.

        Raises:
            EvalSetupError: If no User is connected or they have no
                Conversation.
        """
        snapshot = self._conversation_end_snapshot()
        conversations = self._repositories.conversations
        conversation = conversations.get_latest_for_user(snapshot.user.id)
        if conversation is None:
            raise EvalSetupError("The made-up User has no Conversation")
        writer = DayMemoryWriter(
            self._repositories,
            self._logged_chat_model(),
            self._embedder,
            self._clock,
        )
        writer.write(
            snapshot, conversation, conversations.list_messages(conversation.id)
        )

    def keep_observations(self) -> list[Observation]:
        """Run the Conversation-end Observation step alone, on the latest Conversation.

        It is built the way the app builds it for the quiet gap, with the
        Model Call Log keeping full content, and runs in its own
        Conversation-end trace.

        Returns:
            The Observations it kept.

        Raises:
            EvalSetupError: If no User is connected or they have no
                Conversation.
        """
        snapshot = self._conversation_end_snapshot()
        conversations = self._repositories.conversations
        conversation = conversations.get_latest_for_user(snapshot.user.id)
        if conversation is None:
            raise EvalSetupError("The made-up User has no Conversation")
        keeper = ObservationKeeper(
            self._repositories,
            self._logged_chat_model(),
            self._embedder,
            self._clock,
        )
        return keeper.keep_from(snapshot, conversations.list_messages(conversation.id))

    def keep_patterns(self, new_observations: Sequence[Observation]) -> None:
        """Run the Conversation-end Pattern step alone, on the latest Conversation.

        It is built the way the app builds it for the quiet gap, with the
        Model Call Log keeping full content, and runs in its own
        Conversation-end trace.

        Args:
            new_observations: The Observations the Conversation gave.

        Raises:
            EvalSetupError: If no User is connected or they have no
                Conversation.
        """
        snapshot = self._conversation_end_snapshot()
        conversation = self._repositories.conversations.get_latest_for_user(
            snapshot.user.id
        )
        if conversation is None:
            raise EvalSetupError("The made-up User has no Conversation")
        keeper = PatternKeeper(
            self._repositories,
            self._logged_chat_model(),
            self._embedder,
            self._clock,
        )
        keeper.keep_from(snapshot, new_observations, conversation.id)

    def judge_journeys(self) -> None:
        """Run the Conversation-end Journey judging step alone, on the newest one.

        It is built the way the app builds it for the quiet gap, with the
        Model Call Log keeping full content, and runs in its own
        Conversation-end trace.

        Raises:
            EvalSetupError: If no User is connected or they have no
                Conversation.
        """
        snapshot = self._conversation_end_snapshot()
        conversations = self._repositories.conversations
        conversation = conversations.get_latest_for_user(snapshot.user.id)
        if conversation is None:
            raise EvalSetupError("The made-up User has no Conversation")
        chat_model = self._logged_chat_model()
        judge = JourneyJudge(
            self._repositories,
            chat_model,
            self._embedder,
            self._clock,
            FormulationKeeper(
                self._repositories,
                chat_model,
                self._embedder,
                PastDayTool(self._repositories),
                self._clock,
            ),
            Recognition(
                self._repositories,
                self._clock,
                StageJourneyMaker(self._repositories, self._clock),
            ),
        )
        judge.judge(
            snapshot, conversation.id, conversations.list_messages(conversation.id)
        )

    def ask_conversation_director(self, describe: Callable[[UserSnapshot], str]) -> str:
        """Make the Conversation Director's model call alone, on a described moment.

        It is made as the reply path makes it, with the Model Call Log
        keeping full content, in its own Message trace. Nothing is saved.

        Args:
            describe: Writes what the Director is given, from the made-up
                User as the reply path reads them.

        Returns:
            The model's answer, not yet read.

        Raises:
            EvalSetupError: If no User is connected.
        """
        snapshot = self._snapshot_in_trace(TraceKind.MESSAGE)
        return ask_director_model(
            self._logged_chat_model(), snapshot, describe(snapshot)
        )

    def ask_understand_stage_planner(
        self, describe: Callable[[UserSnapshot, Sequence[Move]], str]
    ) -> tuple[str, list[Move]]:
        """Make the Understand Stage Planner's model call alone, on a described moment.

        It is made as the reply path makes it (the Outlook before the
        planner's prompt, its model and thinking), with the Understand
        stage's Moves, the Model Call Log keeping full content, in its own
        Message trace. Nothing is saved.

        Args:
            describe: Writes what the planner is given, from the made-up User
                as the reply path reads them and the Moves it may make.

        Returns:
            The model's answer, not yet read, and the Moves it was shown.

        Raises:
            EvalSetupError: If no User is connected.
        """
        snapshot = self._snapshot_in_trace(TraceKind.MESSAGE)
        settings = snapshot.settings
        moves = stage_moves(
            self._repositories.moves.list_all(), settings.get(UNDERSTAND_STAGE_MOVES)
        )
        answer = ask_understand_stage_planner_model(
            self._logged_chat_model(), snapshot, describe(snapshot, moves)
        )
        return answer, moves

    def ask_reflect_stage_planner(
        self, describe: Callable[[UserSnapshot, Sequence[Move]], str]
    ) -> tuple[str, list[Move]]:
        """Make the Reflect Stage Planner's model call alone, on a described moment.

        It is made by the reply path's own call, with the Reflect stage's
        Moves, the Model Call Log keeping full content, in its own Message
        trace. Nothing is saved.

        Args:
            describe: Writes what the planner is given, from the made-up User
                as the reply path reads them and the Moves it may make.

        Returns:
            The model's answer, not yet read, and the Moves it was shown.

        Raises:
            EvalSetupError: If no User is connected.
        """
        snapshot = self._snapshot_in_trace(TraceKind.MESSAGE)
        moves = reflect_moves(snapshot, self._repositories.moves.list_all())
        answer = ask_reflect_stage_planner_model(
            self._logged_chat_model(), snapshot, describe(snapshot, moves)
        )
        return answer, moves

    def ask_act_stage_planner(
        self, describe: Callable[[UserSnapshot, Sequence[Move]], str]
    ) -> tuple[str, list[Move]]:
        """Make the Act Stage Planner's model call alone, on a described moment.

        It is made by the reply path's own call, with the Act stage's Moves,
        the Model Call Log keeping full content, in its own Message trace.
        Nothing is saved.

        Args:
            describe: Writes what the planner is given, from the made-up User
                as the reply path reads them and the Moves it may make.

        Returns:
            The model's answer, not yet read, and the Moves it was shown.

        Raises:
            EvalSetupError: If no User is connected.
        """
        snapshot = self._snapshot_in_trace(TraceKind.MESSAGE)
        moves = act_moves(snapshot, self._repositories.moves.list_all())
        answer = ask_act_stage_planner_model(
            self._logged_chat_model(), snapshot, describe(snapshot, moves)
        )
        return answer, moves

    def ask_step_check(self, describe: Callable[[UserSnapshot], str]) -> str:
        """Make the Step Check's model call alone, on a described Conversation.

        It is made as the reply path makes it, with the Model Call Log
        keeping full content, in its own Message trace. Nothing is saved.

        Args:
            describe: Writes what the Step Check is given, from the made-up
                User as the reply path reads them.

        Returns:
            The model's answer, not yet read.

        Raises:
            EvalSetupError: If no User is connected.
        """
        snapshot = self._snapshot_in_trace(TraceKind.MESSAGE)
        return ask_step_check_model(
            self._logged_chat_model(), snapshot, describe(snapshot)
        )

    def ask_check_in(self, describe: Callable[[UserSnapshot], str]) -> str:
        """Make the Check-in model call alone, on a described due Check-in.

        It is made as the Check-in service makes it, with the Model Call
        Log keeping full content, in its own Check-in trace. Nothing is
        saved or sent.

        Args:
            describe: Writes what the Check-in model is given, from the
                made-up User.

        Returns:
            The model's answer, not yet read.

        Raises:
            EvalSetupError: If no User is connected.
        """
        snapshot = self._snapshot_in_trace(TraceKind.CHECK_IN)
        return ask_check_in_model(
            self._logged_chat_model(), snapshot, describe(snapshot)
        )

    def pick_knowledge(
        self, means: str, earlier: Sequence[str], texts: Sequence[str]
    ) -> list[str] | None:
        """Make the Knowledge Fit Check call alone, on every approved item.

        The approved items are loaded into the Eval database first, as on
        every start of the app. The call is made as a Casual or Understand
        reply makes it, with the Model Call Log keeping full content, in its
        own Message trace. Nothing is saved or sent.

        Args:
            means: The Understanding's "They mean" line; "" for none.
            earlier: The User's last few texts before Zeph's last reply.
            texts: The texts of their current Message.

        Returns:
            The names of the items picked, best first; None when the answer
            can't be read.

        Raises:
            EvalSetupError: If no User is connected.
        """
        snapshot = self._snapshot_in_trace(TraceKind.MESSAGE)
        load_approved_knowledge(self._engine, APPROVED_KNOWLEDGE_DIR, self._embedder)
        cards = KnowledgeCards(self._repositories.knowledge_base).current()
        answer = ask_knowledge_fit_check_model(
            self._logged_chat_model(),
            snapshot,
            describe_for_fit_check(means, earlier, texts, cards),
        )
        picked = picked_entries(answer, cards)
        return None if picked is None else [entry.name for entry in picked]

    def ask_curiosity_keeping(
        self, describe: Callable[[UserSnapshot], str]
    ) -> list[Any] | None:
        """Make the Curiosity keeping call alone, on a described Conversation.

        It is made as the Conversation-end step makes it, asked once more
        when its answer can't be read, with the Model Call Log keeping full
        content, in its own Conversation-end trace. Nothing is saved.

        Args:
            describe: Writes what the keeping model is given, from the
                made-up User as a Conversation-end step reads them.

        Returns:
            The Curiosities it wrote, not yet checked; None if both answers
            were unreadable.

        Raises:
            EvalSetupError: If no User is connected.
        """
        snapshot = self._conversation_end_snapshot()
        return ask_curiosity_keeping_model(
            self._logged_chat_model(), snapshot, describe(snapshot)
        )

    def keep_formulations(self) -> None:
        """Run the Conversation-end Formulation step alone, for the made-up User.

        It is built the way the app builds it for the quiet gap, with the
        Model Call Log keeping full content, and runs in its own
        Conversation-end trace.

        Raises:
            EvalSetupError: If no User is connected, or a Formulation call
                failed; it then names the failures logged.
        """
        keeper = FormulationKeeper(
            self._repositories,
            self._logged_chat_model(),
            self._embedder,
            PastDayTool(self._repositories),
            self._clock,
        )
        snapshot = self._conversation_end_snapshot()
        with logged_failures() as failures:
            keeper.keep_for(snapshot)
        if failures:
            raise EvalSetupError("; ".join(["A Formulation call failed", *failures]))

    def _switch_feature_on(self, feature: str) -> None:
        """Switch a Feature on for the made-up User, as an Admin.

        Args:
            feature: The Feature's key, e.g. "pattern_exploring".
        """
        require_status(
            self._client.put(
                f"/api/admin/users/{self._user_id}/features/{feature}",
                json={"switch": "on"},
                headers=self._admin_headers(),
            ),
            200,
            f"Turning {feature} on",
        )

    def _conversation_end_snapshot(self) -> UserSnapshot:
        """Read the made-up User as a Conversation-end step reads them.

        Returns:
            The User, their Features and the Eval database's Platform
            Settings, in a new Conversation-end trace.

        Raises:
            EvalSetupError: If no User is connected.
        """
        return self._snapshot_in_trace(TraceKind.CONVERSATION_END)

    def _snapshot_in_trace(self, kind: TraceKind) -> UserSnapshot:
        """Read the made-up User in a new trace of some kind.

        Args:
            kind: What the trace is for, e.g. a Message.

        Returns:
            The User, their Features and the Eval database's Platform
            Settings, in the new trace.

        Raises:
            EvalSetupError: If no User is connected.
        """
        if self._user_id is None:
            raise EvalSetupError("Connect the made-up User first")
        return UserSnapshotLoader(self._repositories, self._clock).load(
            self._user_id,
            self._repositories.platform_settings.load(),
            start_trace(kind),
        )

    def _logged_chat_model(self) -> UsageRecordingChatModel:
        """Build the chat model a step run alone uses.

        Returns:
            The counted chat model, recording usage and keeping each call's
            full content in the Model Call Log.
        """
        return UsageRecordingChatModel(
            self._chat_model,
            self._photo_viewer,
            UsageLimiter(self._repositories, self._clock),
            ModelCallLog(
                self._repositories,
                self._clock,
                content_for_everyone=True,
                developer_logs=False,
            ),
            self._clock,
        )

    def close(self) -> None:
        """Stop the app."""
        self._client.__exit__(None, None, None)

    def _send(self, update: dict[str, Any]) -> Replies:
        """Post an update to the webhook, then end the wait as if the User paused.

        Args:
            update: The Telegram update.

        Returns:
            What the Companion sent back.
        """
        texts_before = len(self._chat_channel.sent_texts)
        photos_before = len(self._chat_channel.sent_photo_file_ids)
        require_status(
            self._client.post(
                "/telegram/webhook",
                json=update,
                headers={"X-Telegram-Bot-Api-Secret-Token": WEBHOOK_SECRET},
            ),
            200,
            "Sending a message",
        )
        self._timer.end_message_waits()
        return Replies(
            texts=self._chat_channel.sent_texts[texts_before:],
            photo_file_ids=self._chat_channel.sent_photo_file_ids[photos_before:],
        )

    def _user_headers(self) -> dict[str, str]:
        """Build the made-up User's Dashboard API headers.

        Returns:
            The headers.
        """
        token = self._accounts.token_for(USER_AUTH_ID, USER_EMAIL)
        return {"Authorization": f"Bearer {token}"}

    def _admin_headers(self) -> dict[str, str]:
        """Sign in as the Eval's Admin and build their Dashboard API headers.

        Returns:
            The headers.

        Raises:
            EvalSetupError: If the account isn't an Admin.
        """
        token = self._accounts.token_for(ADMIN_AUTH_ID, ADMIN_EMAIL)
        headers = {"Authorization": f"Bearer {token}"}
        me = require_status(
            self._client.get("/api/me", headers=headers), 200, "Signing in the Admin"
        )
        if me["role"] != "admin":
            raise EvalSetupError("The Eval's Admin isn't an Admin")
        return headers
