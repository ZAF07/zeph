from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Column,
    Computed,
    Date,
    DateTime,
    ForeignKey,
    Identity,
    Index,
    Integer,
    LargeBinary,
    MetaData,
    Table,
    Text,
    Time,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.dialects.postgresql import ARRAY, ENUM, JSONB, TSVECTOR
from sqlalchemy.sql import text

EMBEDDING_SIZE = 384

metadata = MetaData()

users = Table(
    "users",
    metadata,
    Column("id", Uuid, primary_key=True),
    Column("auth_id", Text, nullable=False, unique=True),
    Column("email", Text),
    Column("created_at", DateTime(timezone=True), nullable=False),
    Column("name", Text),
    Column("onboarding_reasons", JSONB, nullable=False, server_default="[]"),
    Column("onboarding_note", Text),
    Column("country", Text),
    Column("time_zone", Text),
    Column("ai_notice_acknowledged_at", DateTime(timezone=True)),
    Column("photo_viewing_enabled", Boolean, nullable=False, server_default="true"),
    Column("directness", Text, nullable=False, server_default="balanced"),
    Column("onboarding_completed_at", DateTime(timezone=True)),
    Column("role", Text, nullable=False, server_default="user"),
    Column("check_ins_enabled", Boolean, nullable=False, server_default="false"),
    Column(
        "check_in_frequency",
        Text,
        nullable=False,
        server_default="few_times_a_week",
    ),
    Column("quiet_hours_start", Time, nullable=False, server_default="22:00"),
    Column("quiet_hours_end", Time, nullable=False, server_default="07:30"),
    Column("check_ins_paused", Boolean, nullable=False, server_default="false"),
    Column("check_ins_paused_until", DateTime(timezone=True)),
    Column("check_in_next_due_at", DateTime(timezone=True)),
    Column("check_in_held_back_reason", Text),
    Column("check_in_held_back_until", DateTime(timezone=True)),
    Column("check_in_held_back_due_at", DateTime(timezone=True)),
    Column(
        "check_in_now_requested_by", Uuid, ForeignKey("users.id", ondelete="SET NULL")
    ),
    Column("check_in_now_requested_at", DateTime(timezone=True)),
    Column("settings_changed_in_chat", JSONB, nullable=False, server_default="{}"),
    Column("settings_changed_by_admin", JSONB, nullable=False, server_default="{}"),
    Column("data_deletion_requested_at", DateTime(timezone=True)),
)

telegram_connections = Table(
    "telegram_connections",
    metadata,
    Column(
        "user_id",
        Uuid,
        ForeignKey("users.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    Column("telegram_user_id", BigInteger, nullable=False, unique=True),
    Column("telegram_chat_id", BigInteger, nullable=False),
    Column("telegram_username", Text),
    Column("connected_at", DateTime(timezone=True), nullable=False),
)

connection_tokens = Table(
    "connection_tokens",
    metadata,
    Column("token", Text, primary_key=True),
    Column(
        "user_id",
        Uuid,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    ),
    Column("created_at", DateTime(timezone=True), nullable=False),
    Column("expires_at", DateTime(timezone=True), nullable=False),
    Column("used_at", DateTime(timezone=True)),
    Column("rejected_at", DateTime(timezone=True)),
)

conversations = Table(
    "conversations",
    metadata,
    Column("id", Uuid, primary_key=True),
    Column(
        "user_id",
        Uuid,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    ),
    Column("started_at", DateTime(timezone=True), nullable=False),
    Column("last_message_at", DateTime(timezone=True), nullable=False),
    Column("ended_at", DateTime(timezone=True)),
    Column("processed_at", DateTime(timezone=True)),
    Column(
        "awaits_intelligence_backfill",
        Boolean,
        nullable=False,
        server_default="false",
    ),
    Index(
        "ix_conversations_awaits_intelligence_backfill",
        "user_id",
        "started_at",
        postgresql_where=text("awaits_intelligence_backfill"),
    ),
)

conversation_messages = Table(
    "conversation_messages",
    metadata,
    Column("id", Uuid, primary_key=True),
    Column(
        "conversation_id",
        Uuid,
        ForeignKey("conversations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    ),
    Column("position", BigInteger, Identity(), nullable=False, unique=True),
    Column("direction", Text, nullable=False),
    Column("kind", Text, nullable=False),
    Column("content", Text, nullable=False),
    Column("sent_at", DateTime(timezone=True), nullable=False),
    Column("photos", JSONB, nullable=False, server_default="[]"),
    Column("sticker", JSONB(none_as_null=True)),
    Column("replied_to", JSONB(none_as_null=True)),
    Column("chat_message_id", BigInteger),
)

platform_settings = Table(
    "platform_settings",
    metadata,
    Column("key", Text, primary_key=True),
    Column("value", JSONB, nullable=False),
    Column("updated_at", DateTime(timezone=True), nullable=False),
    Column("updated_by", Uuid, ForeignKey("users.id", ondelete="SET NULL")),
)

copy_slots = Table(
    "copy_slots",
    metadata,
    Column("key", Text, primary_key=True),
    Column("tab", Text, nullable=False),
    Column("tab_name", Text, nullable=False),
    Column("tab_order", Integer, nullable=False),
    Column("slot_order", Integer, nullable=False),
    Column("name", Text, nullable=False),
    Column("text", Text, nullable=False),
    Column("max_length", Integer, nullable=False),
    Column("placeholders", ARRAY(Text), nullable=False),
    Column("updated_at", DateTime(timezone=True), nullable=False),
    Column("updated_by", Uuid, ForeignKey("users.id", ondelete="SET NULL")),
)

helplines = Table(
    "helplines",
    metadata,
    Column("id", Uuid, primary_key=True),
    Column("country", Text),
    Column("name", Text, nullable=False),
    Column("number", Text, nullable=False),
    Column("hours", Text),
    Column("sort_order", Integer, nullable=False),
    Index(
        "helplines_one_international_fallback",
        text("(country IS NULL)"),
        unique=True,
        postgresql_where=text("country IS NULL"),
    ),
)

safeguard_events = Table(
    "safeguard_events",
    metadata,
    Column("id", Uuid, primary_key=True),
    Column(
        "user_id",
        Uuid,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    ),
    Column("risk_type", Text, nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False, index=True),
    Column("helplines_country", Text),
)

memory_categories = Table(
    "memory_categories",
    metadata,
    Column("id", Uuid, primary_key=True),
    Column("name", Text, nullable=False, unique=True),
    Column("description", Text, nullable=False),
    Column("always_include", Boolean, nullable=False),
    Column("archived", Boolean, nullable=False, server_default="false"),
    Column("sort_order", Integer, nullable=False),
)

needs = Table(
    "needs",
    metadata,
    Column("id", Uuid, primary_key=True),
    Column("name", Text, nullable=False, unique=True),
    Column("when_it_fits", Text, nullable=False),
    Column("how_to_reply", Text, nullable=False),
    Column("sort_order", Integer, nullable=False),
    Column("is_fallback", Boolean, nullable=False, server_default="false"),
    Column("curiosities", Text, nullable=False, server_default="only_if_it_fits"),
    Index(
        "needs_one_fallback",
        "is_fallback",
        unique=True,
        postgresql_where=text("is_fallback"),
    ),
)

moves = Table(
    "moves",
    metadata,
    Column("id", Uuid, primary_key=True),
    Column("name", Text, nullable=False),
    Column("when_it_fits", Text, nullable=False),
    Column("how_to_do_it", Text, nullable=False),
    Column("sort_order", Integer, nullable=False),
    Column("needed_feature", Text, nullable=True),
    Column("asks_a_question", Boolean, nullable=False, server_default="false"),
    Column("explains", Boolean, nullable=False, server_default="false"),
    Column("journeys_only", Boolean, nullable=False, server_default="false"),
    Index("moves_name_ignoring_case", text("lower(name)"), unique=True),
)

need_ruled_out_moves = Table(
    "need_ruled_out_moves",
    metadata,
    Column(
        "need_id",
        Uuid,
        ForeignKey("needs.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    Column(
        "move_id",
        Uuid,
        ForeignKey("moves.id", ondelete="CASCADE"),
        primary_key=True,
        index=True,
    ),
)

understandings = Table(
    "understandings",
    metadata,
    Column("id", Uuid, primary_key=True),
    Column("position", BigInteger, Identity(), nullable=False, unique=True),
    Column(
        "user_id",
        Uuid,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    ),
    Column(
        "conversation_id",
        Uuid,
        ForeignKey("conversations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    ),
    Column(
        "message_id",
        Uuid,
        ForeignKey("conversation_messages.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    ),
    Column("form", JSONB, nullable=False),
    Column("is_fallback", Boolean, nullable=False, server_default="false"),
    Column("made_at", DateTime(timezone=True), nullable=False),
)

casual_plans = Table(
    "casual_plans",
    metadata,
    Column("id", Uuid, primary_key=True),
    Column("position", BigInteger, Identity(), nullable=False, unique=True),
    Column(
        "user_id",
        Uuid,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    ),
    Column(
        "conversation_id",
        Uuid,
        ForeignKey("conversations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    ),
    Column(
        "message_id",
        Uuid,
        ForeignKey("conversation_messages.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    ),
    Column("form", JSONB, nullable=False),
    Column("need", Text, nullable=False),
    Column("lead_move", Text),
    Column("support_move", Text),
    Column("next_move", Text),
    Column("next_move_why", Text),
    Column("is_fallback", Boolean, nullable=False, server_default="false"),
    Column("asked_why", Boolean, nullable=False),
    Column("made_at", DateTime(timezone=True), nullable=False),
)

directions = Table(
    "directions",
    metadata,
    Column("id", Uuid, primary_key=True),
    Column("position", BigInteger, Identity(), nullable=False, unique=True),
    Column(
        "user_id",
        Uuid,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    ),
    Column(
        "conversation_id",
        Uuid,
        ForeignKey("conversations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    ),
    Column(
        "message_id",
        Uuid,
        ForeignKey("conversation_messages.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    ),
    Column("direction", Text, nullable=False),
    Column(
        "journey_id",
        Uuid,
        ForeignKey("journeys.id", ondelete="SET NULL"),
        index=True,
    ),
    Column("reason", Text, nullable=False),
    Column("turns_held", Integer, nullable=False),
    Column("drift_count", Integer, nullable=False, server_default="0"),
    Column("asked_director", Boolean, nullable=False),
    Column("made_at", DateTime(timezone=True), nullable=False),
    Column("drifted", Boolean, nullable=False, server_default="false"),
    Column("direct_ask", Boolean, nullable=False, server_default="false"),
    Column(
        "due_journey_id",
        Uuid,
        ForeignKey("journeys.id", ondelete="SET NULL"),
        index=True,
    ),
    Column(
        "held_journey_id",
        Uuid,
        ForeignKey("journeys.id", ondelete="SET NULL"),
        index=True,
    ),
    Column("held_back", Boolean, nullable=False, server_default="false"),
)

direct_asks = Table(
    "direct_asks",
    metadata,
    Column("id", Uuid, primary_key=True),
    Column("position", BigInteger, Identity(), nullable=False, unique=True),
    Column(
        "user_id",
        Uuid,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    ),
    Column(
        "conversation_id",
        Uuid,
        ForeignKey("conversations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    ),
    Column(
        "message_id",
        Uuid,
        ForeignKey("conversation_messages.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    ),
    Column("act_ask", JSONB(none_as_null=True)),
    Column("step_aim", Text, nullable=False),
    Column("next_direction", Text),
    Column("next_journey_id", Uuid, ForeignKey("journeys.id", ondelete="SET NULL")),
    Column("made_at", DateTime(timezone=True), nullable=False),
)

stage_plans = Table(
    "stage_plans",
    metadata,
    Column("id", Uuid, primary_key=True),
    Column("position", BigInteger, Identity(), nullable=False, unique=True),
    Column(
        "user_id",
        Uuid,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    ),
    Column(
        "journey_id",
        Uuid,
        ForeignKey("journeys.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    ),
    Column(
        "conversation_id",
        Uuid,
        ForeignKey("conversations.id", ondelete="SET NULL"),
        index=True,
    ),
    Column(
        "message_id",
        Uuid,
        ForeignKey("conversation_messages.id", ondelete="SET NULL"),
        index=True,
    ),
    Column("step", Text, nullable=False),
    Column("form", JSONB, nullable=False),
    Column("made_at", DateTime(timezone=True), nullable=False),
)

memory_items = Table(
    "memory_items",
    metadata,
    Column("id", Uuid, primary_key=True),
    Column(
        "user_id",
        Uuid,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    ),
    Column(
        "category_id",
        Uuid,
        ForeignKey("memory_categories.id"),
        nullable=False,
    ),
    Column("position", BigInteger, Identity(), nullable=False, unique=True),
    Column("content", Text, nullable=False),
    Column("source", Text, nullable=False),
    Column(
        "source_conversation_id",
        Uuid,
        ForeignKey("conversations.id", ondelete="SET NULL"),
    ),
    Column("created_at", DateTime(timezone=True), nullable=False),
    Column("updated_at", DateTime(timezone=True), nullable=False),
    Column("life_areas", ARRAY(Text), nullable=False, server_default="{}"),
)

day_summaries = Table(
    "day_summaries",
    metadata,
    Column("id", Uuid, primary_key=True),
    Column(
        "user_id",
        Uuid,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    ),
    Column("day", Date, nullable=False),
    Column("summary", Text, nullable=False),
    Column("mood", Text, nullable=False),
    Column("written_at", DateTime(timezone=True), nullable=False),
    Column("embedding", Vector(EMBEDDING_SIZE)),
    Column("offered", Text, nullable=False, server_default=""),
    UniqueConstraint("user_id", "day"),
)

life_threads = Table(
    "life_threads",
    metadata,
    Column("id", Uuid, primary_key=True),
    Column(
        "user_id",
        Uuid,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    ),
    Column("title", Text, nullable=False),
    Column("story", Text, nullable=False),
    Column("people", ARRAY(Text), nullable=False),
    Column("name_keys", ARRAY(Text), nullable=False),
    Column("is_open", Boolean, nullable=False),
    Column("started_at", DateTime(timezone=True), nullable=False),
    Column("updated_at", DateTime(timezone=True), nullable=False),
    Column("last_raised_at", DateTime(timezone=True)),
    Column(
        "last_raised_conversation_id",
        Uuid,
        ForeignKey("conversations.id", ondelete="SET NULL"),
        index=True,
    ),
    Column("last_reaction", Text),
    Column("embedding", Vector(EMBEDDING_SIZE)),
    Column("life_areas", ARRAY(Text), nullable=False, server_default="{}"),
    Index("life_threads_name_keys", "name_keys", postgresql_using="gin"),
)

life_areas = Table(
    "life_areas",
    metadata,
    Column("area", Text, primary_key=True),
    Column("name", Text, nullable=False),
    Column("description", Text, nullable=False),
)

life_map_areas = Table(
    "life_map_areas",
    metadata,
    Column(
        "user_id",
        Uuid,
        ForeignKey("users.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    Column("area", Text, primary_key=True),
    Column("known", Text, nullable=False),
    Column("missing", ARRAY(Text), nullable=False),
    Column("updated_at", DateTime(timezone=True), nullable=False),
)

life_threads_in_mind = Table(
    "life_threads_in_mind",
    metadata,
    Column(
        "conversation_id",
        Uuid,
        ForeignKey("conversations.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    Column(
        "life_thread_id",
        Uuid,
        ForeignKey("life_threads.id", ondelete="CASCADE"),
        primary_key=True,
        index=True,
    ),
    Column("came_to_mind_at", DateTime(timezone=True), nullable=False),
)

user_portraits = Table(
    "user_portraits",
    metadata,
    Column(
        "user_id",
        Uuid,
        ForeignKey("users.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    Column("text", Text),
    Column("written_at", DateTime(timezone=True)),
    Column("rewrite_requested_at", DateTime(timezone=True)),
    Index(
        "ix_user_portraits_rewrite_requested_at",
        "rewrite_requested_at",
        postgresql_where=text("rewrite_requested_at IS NOT NULL"),
    ),
)

curiosities = Table(
    "curiosities",
    metadata,
    Column("id", Uuid, primary_key=True),
    Column("position", BigInteger, Identity(), nullable=False, unique=True),
    Column(
        "user_id",
        Uuid,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    ),
    Column("question", Text, nullable=False),
    Column("why", Text, nullable=False),
    Column("not_before", Date),
    Column("sensitivity", Text, nullable=False),
    Column("state", Text, nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False),
    Column(
        "source_memory_item_id",
        Uuid,
        ForeignKey("memory_items.id", ondelete="CASCADE"),
        index=True,
    ),
    Column(
        "source_life_thread_id",
        Uuid,
        ForeignKey("life_threads.id", ondelete="CASCADE"),
        index=True,
    ),
    Column("raised_at", DateTime(timezone=True)),
    Column(
        "raised_conversation_id",
        Uuid,
        ForeignKey("conversations.id", ondelete="SET NULL"),
        index=True,
    ),
    Column("reaction", Text),
    Column("guess", Text),
    Column("how_sure", Text),
    Column("aim", Text, nullable=False),
    Column("not_after", Date),
    Column("goal", Text),
    Column("guess_kind", Text),
    Column("outcome", Text),
    Column("guess_result", Text),
    Column("times_raised", Integer, nullable=False, server_default="0"),
    Column(
        "formulation_id",
        Uuid,
        ForeignKey("formulations.id", ondelete="CASCADE"),
        index=True,
    ),
    Column(
        "knowledge_version_id",
        Uuid,
        ForeignKey("knowledge_versions.id", ondelete="SET NULL"),
        index=True,
    ),
    Column("life_area", Text),
    Column("purpose", Text),
    Column("missing_point", Text),
    Column(
        "journey_step_id",
        Uuid,
        ForeignKey("journey_steps.id", ondelete="CASCADE"),
        index=True,
    ),
    Column("promised", Boolean, nullable=False, server_default="false"),
    Column("raise_from", DateTime(timezone=False)),
    Column("promise_put_offs", Integer, nullable=False, server_default="0"),
    Column("moment", Text),
    Column("occasion_ids", ARRAY(Uuid), nullable=False, server_default="{}"),
    Column("named_time", Boolean, nullable=False, server_default="false"),
    Column("lead_chat_day", Date),
    Index("ix_curiosities_user_id_state", "user_id", "state"),
)

observations = Table(
    "observations",
    metadata,
    Column("id", Uuid, primary_key=True),
    Column(
        "user_id",
        Uuid,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    ),
    Column(
        "message_id",
        Uuid,
        ForeignKey("conversation_messages.id", ondelete="SET NULL"),
        index=True,
    ),
    Column("type", Text, nullable=False),
    Column("description", Text, nullable=False),
    Column("situation", Text),
    Column("behaviour", Text),
    Column("thought", Text),
    Column("emotion", Text),
    Column("outcome", Text),
    Column("source_excerpt", Text, nullable=False),
    Column("embedding", Vector(EMBEDDING_SIZE), nullable=False),
    Column("occurred_at", DateTime(timezone=True)),
    Column("created_at", DateTime(timezone=True), nullable=False),
    Column("occasion", Text),
    Column("occasion_judged", Boolean, nullable=False, server_default="false"),
    Column(
        "conversation_id",
        Uuid,
        ForeignKey("conversations.id", ondelete="SET NULL"),
        index=True,
    ),
    Column(
        "same_occasion_as",
        Uuid,
        ForeignKey("observations.id", ondelete="SET NULL"),
    ),
    CheckConstraint(
        "type IN ('experience', 'behaviour', 'emotion', 'belief', 'value', "
        "'preference', 'intention')",
        name="ck_observations_type",
    ),
)

patterns = Table(
    "patterns",
    metadata,
    Column("id", Uuid, primary_key=True),
    Column(
        "user_id",
        Uuid,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    ),
    Column("name", Text, nullable=False),
    Column("description", Text, nullable=False),
    Column("situation", Text, nullable=False),
    Column("response", Text, nullable=False),
    Column("reported_outcome", Text),
    Column("status", Text, nullable=False),
    Column("embedding", Vector(EMBEDDING_SIZE), nullable=False),
    Column("first_observed_at", DateTime(timezone=True), nullable=False),
    Column("last_observed_at", DateTime(timezone=True), nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False),
    Column("updated_at", DateTime(timezone=True), nullable=False),
    Column("formulation_checked_at", DateTime(timezone=True)),
    Column("from_lead", Boolean, nullable=False, server_default="false"),
    CheckConstraint(
        "status IN ('emerging', 'established', 'faded')",
        name="ck_patterns_status",
    ),
)

pattern_evidence = Table(
    "pattern_evidence",
    metadata,
    Column("id", Uuid, primary_key=True),
    Column(
        "pattern_id",
        Uuid,
        ForeignKey("patterns.id", ondelete="CASCADE"),
        nullable=False,
    ),
    Column(
        "observation_id",
        Uuid,
        ForeignKey("observations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    ),
    Column("stance", Text, nullable=False),
    Column("reasoning", Text, nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False),
    UniqueConstraint(
        "pattern_id", "observation_id", name="uq_pattern_evidence_pattern_observation"
    ),
    CheckConstraint(
        "stance IN ('supports', 'contradicts', 'unclear')",
        name="ck_pattern_evidence_stance",
    ),
)

formulations = Table(
    "formulations",
    metadata,
    Column("id", Uuid, primary_key=True),
    Column(
        "user_id",
        Uuid,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    ),
    Column(
        "pattern_id",
        Uuid,
        ForeignKey("patterns.id", ondelete="CASCADE"),
        index=True,
    ),
    Column(
        "observation_id",
        Uuid,
        ForeignKey("observations.id", ondelete="CASCADE"),
        index=True,
    ),
    Column(
        "knowledge_version_id",
        Uuid,
        ForeignKey("knowledge_versions.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    ),
    Column("hypothesis", Text, nullable=False),
    Column("reasoning", Text, nullable=False),
    Column("missing_evidence", ARRAY(Text), nullable=False, server_default="{}"),
    Column("exploration_questions", ARRAY(Text), nullable=False, server_default="{}"),
    Column("status", Text, nullable=False),
    Column("shared_at", DateTime(timezone=True)),
    Column("recognised_at", DateTime(timezone=True)),
    Column("rejected_at", DateTime(timezone=True)),
    Column("reacted_at", DateTime(timezone=True)),
    Column("brush_offs", Integer, nullable=False, server_default="0"),
    Column("brushed_off_at", DateTime(timezone=True)),
    Column("plain_name", Text, nullable=False, server_default=""),
    Column("revised_at", DateTime(timezone=True)),
    Column("revised_because", Text, nullable=False, server_default=""),
    Column("set_aside_revised_at", DateTime(timezone=True)),
    Column("recognition_summed_up_at", DateTime(timezone=True)),
    Column("scope", Text, nullable=False, server_default=""),
    Column(
        "merged_into_id",
        Uuid,
        ForeignKey(
            "formulations.id",
            name="fk_formulations_merged_into_id",
            ondelete="SET NULL",
        ),
    ),
    Column("created_at", DateTime(timezone=True), nullable=False),
    Column("updated_at", DateTime(timezone=True), nullable=False),
    CheckConstraint(
        "status IN ('hypothesised', 'exploring', 'supported_and_relevant', "
        "'set_aside')",
        name="ck_formulations_status",
    ),
    CheckConstraint(
        "pattern_id IS NOT NULL OR observation_id IS NOT NULL",
        name="ck_formulations_pattern_or_observation",
    ),
)

journeys = Table(
    "journeys",
    metadata,
    Column("id", Uuid, primary_key=True),
    Column(
        "user_id",
        Uuid,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    ),
    Column(
        "formulation_id",
        Uuid,
        ForeignKey("formulations.id", ondelete="CASCADE"),
        index=True,
    ),
    Column("stage", Text, nullable=False),
    Column("status", Text, nullable=False),
    Column("pause_until", DateTime(timezone=True)),
    Column("paused_at", DateTime(timezone=True)),
    Column("no_count", Integer, nullable=False, server_default="0"),
    Column("brush_offs", Integer, nullable=False, server_default="0"),
    Column("due_conversations", Integer, nullable=False, server_default="0"),
    Column("inconclusive_at", DateTime(timezone=True)),
    Column("created_at", DateTime(timezone=True), nullable=False),
    Column("updated_at", DateTime(timezone=True), nullable=False),
    Column(
        "observation_id",
        Uuid,
        ForeignKey("observations.id", ondelete="CASCADE"),
        index=True,
    ),
    CheckConstraint(
        "stage IN ('understand', 'reflect', 'act')", name="ck_journeys_stage"
    ),
    CheckConstraint(
        "status IN ('active', 'paused', 'ended')", name="ck_journeys_status"
    ),
    Index(
        "ix_journeys_resting_until",
        "pause_until",
        postgresql_where=text("status = 'paused'"),
    ),
)

journey_steps = Table(
    "journey_steps",
    metadata,
    Column("id", Uuid, primary_key=True),
    Column(
        "journey_id",
        Uuid,
        ForeignKey("journeys.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    ),
    Column("position", Integer, nullable=False),
    Column("stage", Text, nullable=False),
    Column("step", Text, nullable=False),
    Column("status", Text, nullable=False),
    Column("goal", Text, nullable=False),
    Column("scheduled_at", DateTime(timezone=True)),
    Column("reached_at", DateTime(timezone=True)),
    Column("outcome", Text),
    Column("outcome_context", JSONB(none_as_null=True)),
    Column("updated_at", DateTime(timezone=True), nullable=False),
    Column("follow_up_held", Boolean, nullable=False, server_default="false"),
    Column("follow_up_retry_at", DateTime(timezone=True)),
    UniqueConstraint("journey_id", "step", name="uq_journey_steps_journey_step"),
    Index(
        "ix_journey_steps_scheduled_at",
        "scheduled_at",
        postgresql_where=text("scheduled_at IS NOT NULL"),
    ),
    CheckConstraint(
        "status IN ('pending', 'in_progress', 'reached', 'skipped')",
        name="ck_journey_steps_status",
    ),
)

declined_journeys = Table(
    "declined_journeys",
    metadata,
    Column(
        "formulation_id",
        Uuid,
        ForeignKey("formulations.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    Column("stage", Text, primary_key=True),
    Column(
        "user_id",
        Uuid,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    ),
    Column("declined_at", DateTime(timezone=True), nullable=False),
)

journey_follow_ups = Table(
    "journey_follow_ups",
    metadata,
    Column("id", Uuid, primary_key=True),
    Column(
        "user_id",
        Uuid,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    ),
    Column(
        "journey_step_id",
        Uuid,
        ForeignKey("journey_steps.id", ondelete="SET NULL"),
        index=True,
    ),
    Column("covered", Text, nullable=False),
    Column("decided_at", DateTime(timezone=True), nullable=False),
    Column("message", Text),
    Column("woven_in", Boolean, nullable=False, server_default="false"),
    Column(
        "conversation_id",
        Uuid,
        ForeignKey("conversations.id", ondelete="SET NULL"),
    ),
    Column("replied_at", DateTime(timezone=True)),
    Column(
        "curiosity_id",
        Uuid,
        ForeignKey("curiosities.id", ondelete="SET NULL"),
        index=True,
    ),
    Index("ix_journey_follow_ups_user_id_decided_at", "user_id", "decided_at"),
)

reflections = Table(
    "reflections",
    metadata,
    Column("id", Uuid, primary_key=True),
    Column(
        "user_id",
        Uuid,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    ),
    Column("journey_id", Uuid, ForeignKey("journeys.id", ondelete="SET NULL")),
    Column("text", Text, nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False),
    UniqueConstraint("journey_id", name="uq_reflections_journey_id"),
    Index("ix_reflections_user_id_created_at", "user_id", "created_at"),
)

change_plans = Table(
    "change_plans",
    metadata,
    Column("id", Uuid, primary_key=True),
    Column(
        "user_id",
        Uuid,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    ),
    Column("journey_id", Uuid, ForeignKey("journeys.id", ondelete="SET NULL")),
    Column("goal", Text, nullable=False),
    Column("goal_context", JSONB(none_as_null=True)),
    Column(
        "practice_version_id",
        Uuid,
        ForeignKey("knowledge_versions.id", ondelete="SET NULL"),
    ),
    Column("practice_name", Text, nullable=False, server_default=""),
    Column("plan_when", Text, nullable=False, server_default=""),
    Column("plan_where", Text, nullable=False, server_default=""),
    Column("plan_how_often", Text, nullable=False, server_default=""),
    Column(
        "follow_up_times",
        ARRAY(DateTime(timezone=True)),
        nullable=False,
        server_default="{}",
    ),
    Column("review_at", DateTime(timezone=True)),
    Column("tries", JSONB, nullable=False, server_default="[]"),
    Column("review_result", Text),
    Column("status", Text, nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False),
    Column("updated_at", DateTime(timezone=True), nullable=False),
    UniqueConstraint("journey_id", name="uq_change_plans_journey_id"),
    Index("ix_change_plans_user_id_created_at", "user_id", "created_at"),
)

journey_asks = Table(
    "journey_asks",
    metadata,
    Column(
        "journey_step_id",
        Uuid,
        ForeignKey("journey_steps.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    Column(
        "conversation_id",
        Uuid,
        ForeignKey("conversations.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    Column(
        "user_id",
        Uuid,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    ),
    Column("asked_at", DateTime(timezone=True), nullable=False),
    Column("raised_by", Text, nullable=False),
    Column("starts_journey", Boolean, nullable=False, server_default="false"),
    Index("ix_journey_asks_user_id_asked_at", "user_id", "asked_at"),
)

formulation_evidence = Table(
    "formulation_evidence",
    metadata,
    Column("id", Uuid, primary_key=True),
    Column(
        "formulation_id",
        Uuid,
        ForeignKey("formulations.id", ondelete="CASCADE"),
        nullable=False,
    ),
    Column(
        "observation_id",
        Uuid,
        ForeignKey("observations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    ),
    Column("stance", Text, nullable=False),
    Column("reasoning", Text, nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False),
    UniqueConstraint(
        "formulation_id",
        "observation_id",
        name="uq_formulation_evidence_formulation_observation",
    ),
    CheckConstraint(
        "stance IN ('supports', 'contradicts', 'unclear')",
        name="ck_formulation_evidence_stance",
    ),
)

move_outcomes = Table(
    "move_outcomes",
    metadata,
    Column("id", Uuid, primary_key=True),
    Column("position", BigInteger, Identity(), nullable=False, unique=True),
    Column(
        "user_id",
        Uuid,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    ),
    Column("move", Text, nullable=False),
    Column("role", Text, nullable=False),
    Column("situation", Text, nullable=False),
    Column("feeling", Text, nullable=False),
    Column("result", Text, nullable=False),
    Column("why", Text, nullable=False),
    Column("made_at", DateTime(timezone=True), nullable=False),
    Column("embedding", Vector(EMBEDDING_SIZE)),
)

shared_photos = Table(
    "shared_photos",
    metadata,
    Column("id", Uuid, primary_key=True),
    Column(
        "user_id",
        Uuid,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    ),
    Column("file_id", Text, nullable=False),
    Column("file_unique_id", Text, nullable=False),
    Column("description", Text, nullable=False),
    Column("note", Text, nullable=False),
    Column("caption", Text, nullable=False),
    Column("sent_at", DateTime(timezone=True), nullable=False),
    Column(
        "conversation_id",
        Uuid,
        ForeignKey("conversations.id", ondelete="SET NULL"),
    ),
)

framework_domain = ENUM(
    "psychology",
    "philosophy",
    "mindfulness",
    name="framework_domain",
    create_type=False,
)
knowledge_item_type = ENUM(
    "construct",
    "mechanism",
    "practice",
    "concept",
    name="knowledge_item_type",
    create_type=False,
)
knowledge_link_kind = ENUM(
    "pairs_with", "targets", name="knowledge_link_kind", create_type=False
)
knowledge_version_status = ENUM(
    "draft", "published", "retired", name="knowledge_version_status", create_type=False
)
knowledge_claim_type = ENUM(
    "definition",
    "mechanism",
    "finding",
    "limitation",
    name="knowledge_claim_type",
    create_type=False,
)
epistemic_status = ENUM(
    "well_established",
    "supported",
    "emerging",
    "contested",
    "theoretical",
    name="epistemic_status",
    create_type=False,
)
claim_evidence_stance = ENUM(
    "supports",
    "contradicts",
    "qualifies",
    name="claim_evidence_stance",
    create_type=False,
)
evidence_review_status = ENUM(
    "unreviewed",
    "reviewed",
    "rejected",
    name="evidence_review_status",
    create_type=False,
)
source_type = ENUM(
    "journal_article",
    "review",
    "meta_analysis",
    "book",
    "book_chapter",
    "guideline",
    "website",
    name="source_type",
    create_type=False,
)
source_access_level = ENUM(
    "open", "paywalled", "unknown", name="source_access_level", create_type=False
)
source_publication_status = ENUM(
    "published",
    "preprint",
    "retracted",
    name="source_publication_status",
    create_type=False,
)

frameworks = Table(
    "frameworks",
    metadata,
    Column("id", Uuid, primary_key=True, server_default=text("gen_random_uuid()")),
    Column("slug", Text, nullable=False, unique=True),
    Column("name", Text, nullable=False),
    Column("domain", framework_domain, nullable=False),
    Column("description", Text, nullable=False, server_default=""),
    Column("purpose", Text, nullable=False, server_default=""),
    Column("limitations", Text, nullable=False, server_default=""),
    Column(
        "created_at",
        DateTime(timezone=True),
        nullable=False,
        server_default=text("now()"),
    ),
    Column(
        "updated_at",
        DateTime(timezone=True),
        nullable=False,
        server_default=text("now()"),
    ),
)

knowledge_items = Table(
    "knowledge_items",
    metadata,
    Column("id", Uuid, primary_key=True, server_default=text("gen_random_uuid()")),
    Column("framework_id", Uuid, ForeignKey("frameworks.id", ondelete="SET NULL")),
    Column("slug", Text, nullable=False, unique=True),
    Column("name", Text, nullable=False),
    Column("type", knowledge_item_type, nullable=False),
    Column("is_active", Boolean, nullable=False, server_default="true"),
    Column(
        "created_at",
        DateTime(timezone=True),
        nullable=False,
        server_default=text("now()"),
    ),
)

knowledge_versions = Table(
    "knowledge_versions",
    metadata,
    Column("id", Uuid, primary_key=True, server_default=text("gen_random_uuid()")),
    Column(
        "knowledge_item_id",
        Uuid,
        ForeignKey("knowledge_items.id", ondelete="CASCADE"),
        nullable=False,
    ),
    Column("version", Integer, nullable=False),
    Column("definition", Text, nullable=False),
    Column("explanation", Text, nullable=False),
    Column("mechanism", Text),
    Column("components", JSONB, nullable=False, server_default="[]"),
    Column("indicators", JSONB, nullable=False, server_default="[]"),
    Column("applicability", ARRAY(Text), nullable=False, server_default="{}"),
    Column("limitations", ARRAY(Text), nullable=False, server_default="{}"),
    Column("aliases", ARRAY(Text), nullable=False, server_default="{}"),
    Column("content", JSONB, nullable=False, server_default="{}"),
    Column("search_text", Text, nullable=False),
    Column(
        "search_vector",
        TSVECTOR,
        Computed("to_tsvector('english', search_text)", persisted=True),
        nullable=False,
    ),
    Column("embedding", Vector(EMBEDDING_SIZE), nullable=False),
    Column("embedding_model", Text, nullable=False),
    Column("status", knowledge_version_status, nullable=False, server_default="draft"),
    Column("reviewed_by", Text),
    Column("reviewed_at", DateTime(timezone=True)),
    Column("published_at", DateTime(timezone=True)),
    Column(
        "created_at",
        DateTime(timezone=True),
        nullable=False,
        server_default=text("now()"),
    ),
    Column("origins", JSONB(none_as_null=True)),
    Column("reflection_questions", JSONB(none_as_null=True)),
    Column("misreadings", JSONB(none_as_null=True)),
    Column("steps", JSONB(none_as_null=True)),
    Column("dose", JSONB(none_as_null=True)),
    Column("signs_its_working", ARRAY(Text)),
    Column("obstacles", JSONB(none_as_null=True)),
    Column("not_when", JSONB(none_as_null=True)),
    Column("examples", JSONB(none_as_null=True)),
    Column("look_alike_questions", JSONB(none_as_null=True)),
    UniqueConstraint("knowledge_item_id", "version"),
)

knowledge_links = Table(
    "knowledge_links",
    metadata,
    Column("id", Uuid, primary_key=True, server_default=text("gen_random_uuid()")),
    Column(
        "from_item_id",
        Uuid,
        ForeignKey("knowledge_items.id", ondelete="CASCADE"),
        nullable=False,
    ),
    Column(
        "to_item_id",
        Uuid,
        ForeignKey("knowledge_items.id", ondelete="CASCADE"),
        nullable=False,
    ),
    Column("kind", knowledge_link_kind, nullable=False),
    Column(
        "created_at",
        DateTime(timezone=True),
        nullable=False,
        server_default=text("now()"),
    ),
    UniqueConstraint("from_item_id", "to_item_id", "kind"),
    CheckConstraint(
        "from_item_id <> to_item_id", name="knowledge_links_join_two_items"
    ),
)

knowledge_claims = Table(
    "knowledge_claims",
    metadata,
    Column("id", Uuid, primary_key=True, server_default=text("gen_random_uuid()")),
    Column(
        "knowledge_version_id",
        Uuid,
        ForeignKey("knowledge_versions.id", ondelete="CASCADE"),
        nullable=False,
    ),
    Column("type", knowledge_claim_type, nullable=False),
    Column("statement", Text, nullable=False),
    Column("scope", Text, nullable=False, server_default=""),
    Column("epistemic_status", epistemic_status, nullable=False),
    Column("limitations", ARRAY(Text), nullable=False, server_default="{}"),
    Column("fact_check_id", Text, nullable=False, server_default=""),
    Column(
        "created_at",
        DateTime(timezone=True),
        nullable=False,
        server_default=text("now()"),
    ),
)

sources = Table(
    "sources",
    metadata,
    Column("id", Uuid, primary_key=True, server_default=text("gen_random_uuid()")),
    Column("title", Text, nullable=False),
    Column("authors", ARRAY(Text), nullable=False, server_default="{}"),
    Column("publication_year", Integer, nullable=False),
    Column("type", source_type, nullable=False),
    Column("doi", Text, unique=True),
    Column("url", Text, nullable=False),
    Column("publisher", Text, nullable=False, server_default=""),
    Column(
        "access_level", source_access_level, nullable=False, server_default="unknown"
    ),
    Column(
        "publication_status",
        source_publication_status,
        nullable=False,
        server_default="published",
    ),
    Column("metadata", JSONB, nullable=False, server_default="{}"),
    Column(
        "retrieved_at",
        DateTime(timezone=True),
        nullable=False,
        server_default=text("now()"),
    ),
    Column(
        "created_at",
        DateTime(timezone=True),
        nullable=False,
        server_default=text("now()"),
    ),
)

claim_evidence = Table(
    "claim_evidence",
    metadata,
    Column("id", Uuid, primary_key=True, server_default=text("gen_random_uuid()")),
    Column(
        "claim_id",
        Uuid,
        ForeignKey("knowledge_claims.id", ondelete="CASCADE"),
        nullable=False,
    ),
    Column(
        "source_id", Uuid, ForeignKey("sources.id", ondelete="RESTRICT"), nullable=False
    ),
    Column("stance", claim_evidence_stance, nullable=False),
    Column("source_locator", Text, nullable=False, server_default=""),
    Column("evidence_summary", Text, nullable=False, server_default=""),
    Column("source_excerpt", Text),
    Column(
        "review_status",
        evidence_review_status,
        nullable=False,
        server_default="unreviewed",
    ),
    Column(
        "created_at",
        DateTime(timezone=True),
        nullable=False,
        server_default=text("now()"),
    ),
)

daily_usage = Table(
    "daily_usage",
    metadata,
    Column(
        "user_id",
        Uuid,
        ForeignKey("users.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    Column("day", Date, primary_key=True),
    Column("web_search_count", Integer, nullable=False, server_default=text("0")),
    Column("message_count", Integer, nullable=False, server_default=text("0")),
    Column("tokens_in", BigInteger, nullable=False, server_default=text("0")),
    Column("tokens_out", BigInteger, nullable=False, server_default=text("0")),
    Column(
        "message_limit_reached", Boolean, nullable=False, server_default=text("false")
    ),
    Column(
        "web_search_limit_reached",
        Boolean,
        nullable=False,
        server_default=text("false"),
    ),
)

stickers = Table(
    "stickers",
    metadata,
    Column("id", Uuid, primary_key=True),
    Column("position", BigInteger, Identity(), nullable=False, unique=True),
    Column("file_id", Text, nullable=False),
    Column("file_unique_id", Text, nullable=False, unique=True),
    Column("emoji", Text),
    Column("set_name", Text),
    Column("preview_file_id", Text),
    Column("note", Text, nullable=False, server_default=""),
    Column("added_at", DateTime(timezone=True), nullable=False),
)

personal_stickers = Table(
    "personal_stickers",
    metadata,
    Column("id", Uuid, primary_key=True),
    Column(
        "user_id",
        Uuid,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    ),
    Column("file_id", Text, nullable=False),
    Column("file_unique_id", Text, nullable=False),
    Column("emoji", Text),
    Column("set_name", Text),
    Column("preview_file_id", Text),
    Column("note", Text, nullable=False),
    Column("kept_at", DateTime(timezone=True), nullable=False),
    Column("last_used_at", DateTime(timezone=True), nullable=False),
    UniqueConstraint("user_id", "file_unique_id"),
)

check_in_kinds = Table(
    "check_in_kinds",
    metadata,
    Column("id", Uuid, primary_key=True),
    Column("name", Text, nullable=False, unique=True),
    Column("description", Text, nullable=False),
    Column("sort_order", Integer, nullable=False),
    Column("sends_shared_photo", Boolean, nullable=False),
    Column("raises_curiosity", Boolean, nullable=False),
    Column("starts_due_journey", Boolean, nullable=False, server_default="false"),
)

check_ins = Table(
    "check_ins",
    metadata,
    Column("id", Uuid, primary_key=True),
    Column(
        "user_id",
        Uuid,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    ),
    Column("outcome", Text, nullable=False),
    Column("kind_id", Uuid, ForeignKey("check_in_kinds.id", ondelete="SET NULL")),
    Column("message", Text),
    Column("skip_reason", Text),
    Column("decided_at", DateTime(timezone=True), nullable=False),
    Column("replied_at", DateTime(timezone=True)),
    Column(
        "shared_photo_id", Uuid, ForeignKey("shared_photos.id", ondelete="SET NULL")
    ),
    Column("curiosity_id", Uuid, ForeignKey("curiosities.id", ondelete="SET NULL")),
    Column("requested_by", Uuid, ForeignKey("users.id", ondelete="SET NULL")),
    Column("woven_in", Boolean, nullable=False, server_default="false"),
    Column(
        "learning_aim_casual_plan_id",
        Uuid,
        ForeignKey("casual_plans.id", ondelete="SET NULL"),
    ),
    Column(
        "replied_in_conversation_id",
        Uuid,
        ForeignKey("conversations.id", ondelete="SET NULL"),
        index=True,
    ),
    Column("journey_id", Uuid, ForeignKey("journeys.id", ondelete="SET NULL")),
    Column("starts_journey", Boolean, nullable=False, server_default="false"),
    Column("opener", Text),
)

feature_switches = Table(
    "feature_switches",
    metadata,
    Column("feature", Text, primary_key=True),
    Column("is_on", Boolean, nullable=False),
    Column("changed_by", Uuid, ForeignKey("users.id", ondelete="SET NULL")),
    Column("changed_at", DateTime(timezone=True)),
)

user_feature_switches = Table(
    "user_feature_switches",
    metadata,
    Column(
        "user_id",
        Uuid,
        ForeignKey("users.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    Column("feature", Text, primary_key=True),
    Column("is_on", Boolean, nullable=False),
    Column("changed_by", Uuid, ForeignKey("users.id", ondelete="SET NULL")),
    Column("changed_at", DateTime(timezone=True), nullable=False),
)

everyone_tier = Table(
    "everyone_tier",
    metadata,
    Column("id", Boolean, primary_key=True, server_default=text("true")),
    Column("tier", Text, nullable=False),
    Column("changed_by", Uuid, ForeignKey("users.id", ondelete="SET NULL")),
    Column("changed_at", DateTime(timezone=True), nullable=False),
    CheckConstraint("id", name="everyone_tier_one_row"),
    CheckConstraint(
        "tier IN ('understand', 'reflect', 'act')", name="everyone_tier_tier"
    ),
)

user_tiers = Table(
    "user_tiers",
    metadata,
    Column(
        "user_id",
        Uuid,
        ForeignKey("users.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    Column("tier", Text, nullable=False),
    Column("changed_by", Uuid, ForeignKey("users.id", ondelete="SET NULL")),
    Column("changed_at", DateTime(timezone=True), nullable=False),
    CheckConstraint("tier IN ('understand', 'reflect', 'act')", name="user_tiers_tier"),
)

pending_auth_account_deletions = Table(
    "pending_auth_account_deletions",
    metadata,
    Column("auth_id", Text, primary_key=True),
    Column("added_at", DateTime(timezone=True), nullable=False),
)

model_calls = Table(
    "model_calls",
    metadata,
    Column("id", Uuid, primary_key=True),
    Column("position", BigInteger, Identity(), nullable=False, unique=True),
    Column("trace_id", Uuid, nullable=False, index=True),
    Column("trace_kind", Text, nullable=False),
    Column(
        "user_id",
        Uuid,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    ),
    Column("step", Text, nullable=False),
    Column("model", Text, nullable=False),
    Column("thinking", Boolean, nullable=False, server_default="false"),
    Column("started_at", DateTime(timezone=True), nullable=False, index=True),
    Column("duration_ms", Integer, nullable=False),
    Column("tokens_in", Integer, nullable=False),
    Column("tokens_out", Integer, nullable=False),
    Column("error", Text),
    Column("tools_called", JSONB, nullable=False, server_default="[]"),
    Column("content", JSONB(none_as_null=True)),
    Column("understanding_shape", JSONB(none_as_null=True)),
    Column("check_in_shape", JSONB(none_as_null=True)),
    Column("casual_plan_shape", JSONB(none_as_null=True)),
    Column("curiosity_keeping_shape", JSONB(none_as_null=True)),
    Column("stage_plan_shape", JSONB(none_as_null=True)),
)

eval_cases = Table(
    "eval_cases",
    metadata,
    Column("key", Text, primary_key=True),
    Column("position", BigInteger, Identity(), nullable=False, unique=True),
    Column("eval", Text, nullable=False, index=True),
    Column("content", JSONB, nullable=False),
    Column("archived", Boolean, nullable=False, server_default="false"),
    Column("edited", Boolean, nullable=False, server_default="false"),
    Column("created_at", DateTime(timezone=True), nullable=False),
    Column("created_by", Uuid, ForeignKey("users.id", ondelete="SET NULL")),
    Column("updated_at", DateTime(timezone=True), nullable=False),
    Column("updated_by", Uuid, ForeignKey("users.id", ondelete="SET NULL")),
)

eval_images = Table(
    "eval_images",
    metadata,
    Column("name", Text, primary_key=True),
    Column("content", LargeBinary, nullable=False),
    Column("media_type", Text, nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False),
)

eval_judge_settings = Table(
    "eval_judge_settings",
    metadata,
    Column("key", Text, primary_key=True),
    Column("value", JSONB, nullable=False),
    Column("updated_at", DateTime(timezone=True), nullable=False),
    Column("updated_by", Uuid, ForeignKey("users.id", ondelete="SET NULL")),
)

eval_runs = Table(
    "eval_runs",
    metadata,
    Column("id", Uuid, primary_key=True),
    Column("position", BigInteger, Identity(), nullable=False, unique=True),
    Column("started_by", Uuid, ForeignKey("users.id", ondelete="SET NULL")),
    Column("started_from", Text, nullable=False),
    Column("state", Text, nullable=False, index=True),
    Column("evals", JSONB, nullable=False),
    Column("repeats", Integer, nullable=False, server_default="1"),
    Column("queued_at", DateTime(timezone=True), nullable=False),
    Column("started_at", DateTime(timezone=True)),
    Column("finished_at", DateTime(timezone=True)),
    Column("settings_snapshot", JSONB(none_as_null=True)),
    Column("judge_snapshot", JSONB(none_as_null=True)),
    Column("cases_snapshot", JSONB(none_as_null=True)),
    Column("case_keys", JSONB, nullable=False, server_default="[]"),
    Column("cancel_requested", Boolean, nullable=False, server_default="false"),
    Column("token_limit", Integer),
    Column("rerun_of", Uuid, ForeignKey("eval_runs.id", ondelete="SET NULL")),
    Column("needs_snapshot", JSONB, nullable=False, server_default="[]"),
    Column("moves_snapshot", JSONB, nullable=False, server_default="[]"),
)

eval_variants = Table(
    "eval_variants",
    metadata,
    Column(
        "run_id",
        Uuid,
        ForeignKey("eval_runs.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    Column("letter", Text, primary_key=True),
    Column("setting_overrides", JSONB, nullable=False, server_default="{}"),
    Column("made_live_by", Uuid, ForeignKey("users.id", ondelete="SET NULL")),
    Column("made_live_at", DateTime(timezone=True)),
    Column("applied_keys", JSONB, nullable=False, server_default="[]"),
    Column("left_out_keys", JSONB, nullable=False, server_default="[]"),
)

eval_case_results = Table(
    "eval_case_results",
    metadata,
    Column("id", Uuid, primary_key=True),
    Column("position", BigInteger, Identity(), nullable=False, unique=True),
    Column(
        "run_id",
        Uuid,
        ForeignKey("eval_runs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    ),
    Column("variant", Text, nullable=False),
    Column("try_number", Integer, nullable=False),
    Column("case_key", Text, nullable=False, index=True),
    Column("eval", Text, nullable=False),
    Column("case_content", JSONB, nullable=False),
    Column("outcome", Text, nullable=False),
    Column("checks", JSONB, nullable=False),
    Column("facts", JSONB, nullable=False),
    Column("notes", JSONB, nullable=False),
    Column("error", Text, nullable=False, server_default=""),
    Column("tokens_in", Integer, nullable=False),
    Column("tokens_out", Integer, nullable=False),
    Column("duration_ms", Integer, nullable=False),
    Column("finished_at", DateTime(timezone=True), nullable=False),
    Column("tokens_by_model", JSONB, nullable=False, server_default="{}"),
)

eval_model_calls = Table(
    "eval_model_calls",
    metadata,
    Column("id", Uuid, primary_key=True),
    Column("position", BigInteger, Identity(), nullable=False, unique=True),
    Column(
        "case_result_id",
        Uuid,
        ForeignKey("eval_case_results.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    ),
    Column("made_up_user_id", Uuid, nullable=False),
    Column("trace_id", Uuid, nullable=False),
    Column("trace_kind", Text, nullable=False),
    Column("step", Text, nullable=False),
    Column("model", Text, nullable=False),
    Column("thinking", Boolean, nullable=False),
    Column("started_at", DateTime(timezone=True), nullable=False),
    Column("duration_ms", Integer, nullable=False),
    Column("tokens_in", Integer, nullable=False),
    Column("tokens_out", Integer, nullable=False),
    Column("error", Text),
    Column("tools_called", JSONB, nullable=False),
    Column("content", JSONB(none_as_null=True)),
    Column("understanding_shape", JSONB(none_as_null=True)),
    Column("check_in_shape", JSONB(none_as_null=True)),
    Column("casual_plan_shape", JSONB(none_as_null=True)),
    Column("curiosity_keeping_shape", JSONB(none_as_null=True)),
    Column("stage_plan_shape", JSONB(none_as_null=True)),
)

gap_notes = Table(
    "gap_notes",
    metadata,
    Column("id", Uuid, primary_key=True),
    Column("position", BigInteger, Identity(), nullable=False, unique=True),
    Column(
        "user_id",
        Uuid,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    ),
    Column(
        "journey_id",
        Uuid,
        ForeignKey("journeys.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    ),
    Column("journey_step_id", Uuid),
    Column(
        "conversation_id",
        Uuid,
        ForeignKey("conversations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    ),
    Column(
        "direction_id",
        Uuid,
        ForeignKey("directions.id", ondelete="SET NULL"),
        index=True,
    ),
    Column("kind", Text, nullable=False),
    Column("gap", Text, nullable=False),
    Column("quote", Text, nullable=False),
    Column("context", JSONB, nullable=False),
    Column("made_at", DateTime(timezone=True), nullable=False),
)

journey_questions = Table(
    "journey_questions",
    metadata,
    Column("id", Uuid, primary_key=True),
    Column("position", BigInteger, Identity(), nullable=False, unique=True),
    Column(
        "user_id",
        Uuid,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    ),
    Column(
        "journey_id",
        Uuid,
        ForeignKey("journeys.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    ),
    Column("question", Text, nullable=False),
    Column("why", Text, nullable=False),
    Column("state", Text, nullable=False),
    Column("status", Text, nullable=False),
    Column("held_reason", Text, nullable=False, server_default=""),
    Column("asked_at", DateTime(timezone=True)),
    Column("answer", Text),
    Column("answer_context", JSONB(none_as_null=True)),
    Column("created_at", DateTime(timezone=True), nullable=False),
    Column("updated_at", DateTime(timezone=True), nullable=False),
    CheckConstraint(
        "status IN ('queued', 'asked', 'answered', 'held')",
        name="ck_journey_questions_status",
    ),
)

journey_matching_words = Table(
    "journey_matching_words",
    metadata,
    Column("id", Uuid, primary_key=True),
    Column("position", BigInteger, Identity(), nullable=False, unique=True),
    Column(
        "user_id",
        Uuid,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    ),
    Column(
        "journey_id",
        Uuid,
        ForeignKey("journeys.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    ),
    Column("quote", Text, nullable=False),
    Column("context", JSONB, nullable=False),
    Column("fit", Text, nullable=False),
    Column("part", Text, nullable=False, server_default=""),
    Column("kept_at", DateTime(timezone=True), nullable=False),
    CheckConstraint(
        "fit IN ('fits', 'does_not_fit', 'unclear')",
        name="ck_journey_matching_words_fit",
    ),
)

journey_knowledge_offered = Table(
    "journey_knowledge_offered",
    metadata,
    Column("id", Uuid, primary_key=True),
    Column("position", BigInteger, Identity(), nullable=False, unique=True),
    Column(
        "user_id",
        Uuid,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    ),
    Column(
        "journey_id",
        Uuid,
        ForeignKey("journeys.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    ),
    Column("knowledge_version_id", Uuid, nullable=False),
    Column("name", Text, nullable=False),
    Column("said", Text, nullable=False),
    Column("landed", Text, nullable=False),
    Column("offered_at", DateTime(timezone=True), nullable=False),
    CheckConstraint(
        "landed IN ('landed', 'did_not_land', 'no_reaction')",
        name="ck_journey_knowledge_offered_landed",
    ),
)

recognition_points = Table(
    "recognition_points",
    metadata,
    Column("id", Uuid, primary_key=True),
    Column("position", BigInteger, Identity(), nullable=False, unique=True),
    Column(
        "user_id",
        Uuid,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    ),
    Column(
        "formulation_id",
        Uuid,
        ForeignKey("formulations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    ),
    Column(
        "conversation_id",
        Uuid,
        ForeignKey("conversations.id", ondelete="SET NULL"),
        index=True,
    ),
    Column("point", Text, nullable=False),
    Column("quote", Text, nullable=False),
    Column("context", JSONB, nullable=False),
    Column("met_at", DateTime(timezone=True), nullable=False),
)
