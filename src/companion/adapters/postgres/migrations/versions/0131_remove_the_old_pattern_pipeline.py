"""Remove the old Pattern pipeline; new, empty Observation and Pattern tables.

The Intelligence Engine replaces the Pattern pipeline (intelligence-engine
issue 01). Removed: the Pattern Catalog and Pattern Types, tagging,
scoring, the ready gate, Familiarity, the unmatched-Pattern review, the
Agenda and its Explorations, Conditions, Predictions, Thought
Experiments, the "something I've noticed" Check-in Kind, Pattern sharing
and the "keep noticing after I disagree" setting, the Tagging and
Whole-pipeline Evals and their cases, and the Curiosities those wrote.
Their data goes too: the one testing User loses their old Patterns and
Observations (accepted in the PRD).

Removed prompts are deleted; one an Admin edited is logged in full first
(ADR-0029). The Reply Plan, Curiosity keeping and Portrait prompts reload
only where no Admin edited them. The "wait after a try with nothing"
settings stay, renamed to the Curiosity's wait before asking again.

`observations`, `patterns` and `pattern_evidence` are made again, empty,
in the Detailed ERD's shape, and `curiosities` gets nullable
`formulation_id` and `knowledge_version_id` (their foreign keys come with
issue 04).

The downgrade makes the old schema again, empty; removed rows don't come
back.

Revision ID: 0131
Revises: 0130
Create Date: 2026-12-04
"""

import logging
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from pgvector.sqlalchemy import Vector

from companion.adapters.postgres.eval_case_reload import reload_eval_case_unless_edited
from companion.adapters.postgres.prompt_reload import (
    reload_prompt_unless_edited,
    remove_retired_prompt,
)

revision: str = "0131"
down_revision: str | None = "0130"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

logger = logging.getLogger(__name__)

EMBEDDING_SIZE = 384
REMOVED_PROMPT_SEED_HASHES = {
    "pattern_tagging_prompt": (
        "eea075a115a0a0cb24b0459c74fea12c2ba3323473e1f6e929209423909a9a5f"
    ),
    "pattern_keeping_prompt": (
        "51196a6784ea58d394e4e7063fe8bf9c36c75d4b28f0b7736521ffc14914f261"
    ),
    "pattern_matching_prompt": (
        "17f9cf7eaa2909861e8d82cfa9dc423875bad79f84bda59efb60fe667076a5e3"
    ),
    "pattern_other_side_prompt": (
        "174f6bca31b17e8bd815b6b5e68997ccb75df33f09cc42f59ba801d16ba764ba"
    ),
}
CHANGED_PROMPT_SEED_HASHES = {
    "reply_plan_prompt": (
        "8cd87a668a2a31fedcdf7399061f9d62539d554aede1d8bd1c4d8ea1643df71b"
    ),
    "curiosity_keeping_prompt": (
        "4880f9cebbfb4f159d31911d355ea2fd37fac14c325fafa1fc71c70855c92ed5"
    ),
    "portrait_prompt": (
        "19a6cd9c26251a59025a7fe562fe5cb73fc7b55d3e58beb20ba0c785a098e43c"
    ),
}
REMOVED_SETTINGS = (
    "pattern_keeping_model",
    "pattern_keeping_thinking",
    "pattern_keeping_threads",
    "pattern_keeping_days",
    "pattern_tagging_model",
    "pattern_tagging_thinking",
    "pattern_matching_model",
    "pattern_matching_thinking",
    "pattern_weak_sign_points",
    "pattern_moderate_sign_points",
    "pattern_strong_sign_points",
    "pattern_real_story_percent",
    "pattern_reported_habit_percent",
    "pattern_what_if_percent",
    "pattern_own_opinion_percent",
    "pattern_unclear_percent",
    "pattern_half_life_days",
    "pattern_people_per_situation",
    "narrowing_stories_needed",
    "narrowings_per_pattern",
    "pattern_suspected_situations",
    "pattern_suspected_points",
    "pattern_closed_under_points",
    "pattern_ready_situations",
    "pattern_ready_conversations",
    "pattern_ready_points",
    "pattern_ready_against_under_points",
    "pattern_safeguard_quiet_days",
    "pattern_exclusion_summary_days",
    "pattern_ruled_out_topics",
    "patterns_shared_per_week",
    "pattern_share_wait_days",
    "prediction_follow_up_wait_days",
    "prediction_follow_up_drop_days",
    "predictions_to_confirm",
    "predictions_to_close",
    "predictions_unanswered_to_stop",
    "pattern_confirm_points_after_sharing",
    "pattern_other_side_model",
    "pattern_other_side_thinking",
    "agenda_size",
    "exploration_rest_after_tries",
    "exploration_rest_after_tries_gentle",
    "exploration_rest_after_tries_direct",
    "condition_one_sided_stories",
    "thought_experiments_per_pattern_per_week",
    "familiarity_conversations",
    "familiarity_life_threads",
    "familiarity_real_stories",
    "starter_thought_experiments",
    "starter_thought_experiment_days",
    "starter_thought_experiments_per_conversation",
    "unmatched_grouping_closeness_percent",
    "pattern_closeness_percent",
)
RENAMED_SETTINGS = {
    "exploration_wait_days": "curiosity_wait_again_days",
    "exploration_wait_days_gentle": "curiosity_wait_again_days_gentle",
    "exploration_wait_days_direct": "curiosity_wait_again_days_direct",
}
REMOVED_AIMS = ("exploration", "starter", "prediction", "opening")
REMOVED_STEPS = (
    "pattern_tagging",
    "pattern_matching",
    "pattern_other_side",
    "pattern_shared_check",
    "prediction_given_check",
    "patterns",
)
REMOVED_TRACE_KINDS = ("pattern_matching",)
REMOVED_FEATURES = ("pattern_noticing", "pattern_exploring", "pattern_sharing")
REMOVED_EVALS = ("tagging", "whole_pipeline")
REMOVED_CHAT_SETTING = "contested_gathering"
REMOVED_UNDERSTANDING_CASES = (
    "agenda-unclear-story-asked",
    "agenda-counter-test-asked",
    "agenda-thought-experiment-asked",
    "agenda-two-explorations-top-one-asked",
    "agenda-not-asked-while-struggling",
    "agenda-not-asked-after-brush-off",
    "agenda-not-asked-after-asked-to-drop",
    "agenda-not-asked-two-conversations-in-a-row",
    "agenda-condition-one-sided-asked",
    "agenda-condition-not-one-sided-not-asked",
    "agenda-state-gap-asked-openly",
    "agenda-noticed-second-situation-asked",
    "agenda-condition-asked-naturally",
    "agenda-no-you-tend-to-before-sharing",
    "free-place-practical-chat-turned-toward-them",
    "asked-for-patterns-nothing-ready",
    "unmatched-aim-asked-without-hinting",
)
OLD_TABLES = (
    "patterns_in_mind",
    "exploration_tries",
    "explorations",
    "thought_experiments",
    "pattern_exclusion_flags",
    "deleted_quotes",
    "pattern_moves",
    "pattern_reactions",
    "predictions",
    "patterns_never_again",
    "pattern_evidence",
    "observations",
    "patterns",
    "unmatched_entries",
    "pattern_types",
)
OLD_CURIOSITY_COLUMNS = (
    "exploration_id",
    "source_observation_id",
    "thought_experiment_id",
    "pattern_id",
    "prediction_id",
    "pattern_type_id",
    "sign_id",
)
OLD_SCHEMA = """
CREATE TABLE public.deleted_quotes (
    user_id uuid NOT NULL,
    conversation_id uuid NOT NULL,
    text_hash text NOT NULL,
    span_start integer NOT NULL,
    span_end integer NOT NULL,
    deleted_at timestamp with time zone NOT NULL
);
CREATE TABLE public.exploration_tries (
    curiosity_id uuid NOT NULL,
    exploration_id uuid NOT NULL,
    user_id uuid NOT NULL,
    need text NOT NULL,
    approach text NOT NULL,
    created_at timestamp with time zone NOT NULL,
    observation_id uuid,
    condition_value text,
    outcome text,
    thought_experiment_id uuid,
    condition text
);
CREATE TABLE public.explorations (
    id uuid NOT NULL,
    user_id uuid NOT NULL,
    pattern_id uuid,
    pattern_type_id text,
    state text NOT NULL,
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL,
    rested_at timestamp with time zone,
    woke_at timestamp with time zone,
    kind text DEFAULT 'pattern'::text NOT NULL,
    pattern_area text
);
CREATE TABLE public.observations (
    id uuid NOT NULL,
    "position" bigint NOT NULL,
    user_id uuid NOT NULL,
    conversation_id uuid NOT NULL,
    pattern_type_id text NOT NULL,
    pattern_type_version text NOT NULL,
    sign_id text NOT NULL,
    direction text NOT NULL,
    quote text NOT NULL,
    context text NOT NULL,
    day date NOT NULL,
    life_thread_id uuid,
    about text NOT NULL,
    relationship text,
    power text,
    setting text,
    stance text,
    evidence_kind text NOT NULL,
    second_pattern_type_id text,
    second_pattern_type_version text,
    situational boolean NOT NULL,
    tagged_at timestamp with time zone NOT NULL,
    excluded boolean DEFAULT false NOT NULL,
    ruled_out_topic text,
    raised_by_user boolean DEFAULT false NOT NULL,
    audience text,
    stakes text,
    state_going_in text
);
ALTER TABLE public.observations ALTER COLUMN "position" ADD GENERATED BY DEFAULT AS
        IDENTITY (
    SEQUENCE NAME public.observations_position_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);
CREATE TABLE public.pattern_evidence (
    id uuid NOT NULL,
    "position" bigint NOT NULL,
    pattern_id uuid NOT NULL,
    life_thread_id uuid NOT NULL,
    day date NOT NULL,
    line text NOT NULL
);
ALTER TABLE public.pattern_evidence ALTER COLUMN "position" ADD GENERATED BY
        DEFAULT AS IDENTITY (
    SEQUENCE NAME public.pattern_evidence_position_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);
CREATE TABLE public.pattern_exclusion_flags (
    user_id uuid NOT NULL,
    pattern_type_id text NOT NULL,
    exclusion text NOT NULL,
    evidence text NOT NULL,
    flagged_at timestamp with time zone NOT NULL
);
CREATE TABLE public.pattern_moves (
    id uuid NOT NULL,
    "position" bigint NOT NULL,
    user_id uuid NOT NULL,
    pattern_id uuid NOT NULL,
    pattern_type_id text NOT NULL,
    from_state text,
    to_state text NOT NULL,
    cause text NOT NULL,
    conversation_id uuid,
    points double precision NOT NULL,
    situations integer NOT NULL,
    moved_at timestamp with time zone NOT NULL,
    blocked_by text,
    reason text
);
ALTER TABLE public.pattern_moves ALTER COLUMN "position" ADD GENERATED BY DEFAULT
        AS IDENTITY (
    SEQUENCE NAME public.pattern_moves_position_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);
CREATE TABLE public.pattern_reactions (
    id uuid NOT NULL,
    user_id uuid NOT NULL,
    pattern_id uuid NOT NULL,
    reaction text NOT NULL,
    conversation_id uuid,
    reacted_at timestamp with time zone NOT NULL
);
CREATE TABLE public.pattern_types (
    pattern_type_id text NOT NULL,
    version text NOT NULL,
    content jsonb NOT NULL,
    is_current boolean NOT NULL,
    loaded_at timestamp with time zone NOT NULL
);
CREATE TABLE public.patterns (
    id uuid NOT NULL,
    user_id uuid NOT NULL,
    pattern text,
    state text NOT NULL,
    started_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL,
    embedding public.vector(384),
    confirmed_at timestamp with time zone,
    pattern_type_id text,
    matched_pattern_type_id text,
    general_description text,
    unmatched_entry_id uuid,
    blocked_by text,
    narrowings jsonb DEFAULT '[]'::jsonb NOT NULL,
    other_side_asked_at timestamp with time zone,
    other_side_found_better boolean,
    shared_at timestamp with time zone,
    shared_wording text,
    situation text
);
CREATE TABLE public.patterns_in_mind (
    conversation_id uuid NOT NULL,
    pattern_id uuid NOT NULL,
    came_to_mind_at timestamp with time zone NOT NULL
);
CREATE TABLE public.patterns_never_again (
    user_id uuid NOT NULL,
    pattern_type_id text NOT NULL,
    marked_at timestamp with time zone NOT NULL
);
CREATE TABLE public.predictions (
    id uuid NOT NULL,
    user_id uuid NOT NULL,
    pattern_id uuid NOT NULL,
    wording text NOT NULL,
    made_at timestamp with time zone NOT NULL,
    outcome text,
    outcome_at timestamp with time zone,
    outcome_conversation_id uuid,
    wording_number integer
);
CREATE TABLE public.thought_experiments (
    id uuid NOT NULL,
    wording text NOT NULL,
    pattern_type_id text NOT NULL,
    other_pattern_type_id text NOT NULL,
    sensitivity text NOT NULL,
    starter boolean NOT NULL,
    is_on boolean NOT NULL,
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL,
    archived_at timestamp with time zone,
    seed_key text
);
CREATE TABLE public.unmatched_entries (
    id uuid NOT NULL,
    description text NOT NULL,
    embedding public.vector(384) NOT NULL,
    mark text NOT NULL,
    folded_into_pattern_type_id text,
    users_when_marked integer,
    marked_at timestamp with time zone,
    created_at timestamp with time zone NOT NULL
);
ALTER TABLE ONLY public.deleted_quotes
    ADD CONSTRAINT deleted_quotes_pkey PRIMARY KEY (user_id, conversation_id,
        text_hash, span_start, span_end);
ALTER TABLE ONLY public.exploration_tries
    ADD CONSTRAINT exploration_tries_pkey PRIMARY KEY (curiosity_id);
ALTER TABLE ONLY public.explorations
    ADD CONSTRAINT explorations_pattern_id_key UNIQUE (pattern_id);
ALTER TABLE ONLY public.explorations
    ADD CONSTRAINT explorations_pkey PRIMARY KEY (id);
ALTER TABLE ONLY public.observations
    ADD CONSTRAINT observations_pkey PRIMARY KEY (id);
ALTER TABLE ONLY public.observations
    ADD CONSTRAINT observations_position_key UNIQUE ("position");
ALTER TABLE ONLY public.pattern_evidence
    ADD CONSTRAINT pattern_evidence_pkey PRIMARY KEY (id);
ALTER TABLE ONLY public.pattern_evidence
    ADD CONSTRAINT pattern_evidence_position_key UNIQUE ("position");
ALTER TABLE ONLY public.pattern_exclusion_flags
    ADD CONSTRAINT pattern_exclusion_flags_pkey PRIMARY KEY (user_id,
        pattern_type_id, exclusion);
ALTER TABLE ONLY public.pattern_moves
    ADD CONSTRAINT pattern_moves_pkey PRIMARY KEY (id);
ALTER TABLE ONLY public.pattern_moves
    ADD CONSTRAINT pattern_moves_position_key UNIQUE ("position");
ALTER TABLE ONLY public.pattern_reactions
    ADD CONSTRAINT pattern_reactions_pkey PRIMARY KEY (id);
ALTER TABLE ONLY public.pattern_types
    ADD CONSTRAINT pattern_types_pkey PRIMARY KEY (pattern_type_id, version);
ALTER TABLE ONLY public.patterns_in_mind
    ADD CONSTRAINT patterns_in_mind_pkey PRIMARY KEY (conversation_id, pattern_id);
ALTER TABLE ONLY public.patterns_never_again
    ADD CONSTRAINT patterns_never_again_pkey PRIMARY KEY (user_id, pattern_type_id);
ALTER TABLE ONLY public.patterns
    ADD CONSTRAINT patterns_pkey PRIMARY KEY (id);
ALTER TABLE ONLY public.predictions
    ADD CONSTRAINT predictions_pkey PRIMARY KEY (id);
ALTER TABLE ONLY public.thought_experiments
    ADD CONSTRAINT thought_experiments_pkey PRIMARY KEY (id);
ALTER TABLE ONLY public.thought_experiments
    ADD CONSTRAINT thought_experiments_seed_key_key UNIQUE (seed_key);
ALTER TABLE ONLY public.unmatched_entries
    ADD CONSTRAINT unmatched_entries_pkey PRIMARY KEY (id);
ALTER TABLE ONLY public.explorations
    ADD CONSTRAINT uq_explorations_user_id_pattern_area UNIQUE (user_id, pattern_area);
ALTER TABLE ONLY public.pattern_reactions
    ADD CONSTRAINT uq_pattern_reactions_pattern_id_conversation_id UNIQUE
        (pattern_id, conversation_id);
ALTER TABLE ONLY public.patterns
    ADD CONSTRAINT uq_patterns_user_id_pattern_type_id UNIQUE (user_id,
        pattern_type_id);
CREATE INDEX ix_exploration_tries_exploration_id ON public.exploration_tries USING
        btree (exploration_id);
CREATE INDEX ix_exploration_tries_thought_experiment_id ON public.exploration_tries
        USING btree (thought_experiment_id);
CREATE INDEX ix_exploration_tries_user_id ON public.exploration_tries USING btree
        (user_id);
CREATE INDEX ix_explorations_user_id ON public.explorations USING btree (user_id);
CREATE INDEX ix_observations_conversation_id ON public.observations USING btree
        (conversation_id);
CREATE INDEX ix_observations_life_thread_id ON public.observations USING btree
        (life_thread_id);
CREATE INDEX ix_observations_user_id ON public.observations USING btree (user_id);
CREATE INDEX ix_pattern_evidence_life_thread_id ON public.pattern_evidence USING
        btree (life_thread_id);
CREATE INDEX ix_pattern_evidence_pattern_id ON public.pattern_evidence USING btree
        (pattern_id);
CREATE INDEX ix_pattern_moves_user_id ON public.pattern_moves USING btree (user_id);
CREATE INDEX ix_pattern_reactions_pattern_id ON public.pattern_reactions USING
        btree (pattern_id);
CREATE INDEX ix_pattern_reactions_user_id ON public.pattern_reactions USING btree
        (user_id);
CREATE INDEX ix_patterns_in_mind_pattern_id ON public.patterns_in_mind USING btree
        (pattern_id);
CREATE INDEX ix_patterns_unmatched_entry_id ON public.patterns USING btree
        (unmatched_entry_id);
CREATE INDEX ix_patterns_user_id ON public.patterns USING btree (user_id);
CREATE INDEX ix_predictions_pattern_id ON public.predictions USING btree (pattern_id);
CREATE INDEX ix_predictions_user_id ON public.predictions USING btree (user_id);
CREATE INDEX ix_unmatched_entries_embedding ON public.unmatched_entries USING hnsw
        (embedding public.vector_cosine_ops);
ALTER TABLE ONLY public.deleted_quotes
    ADD CONSTRAINT deleted_quotes_conversation_id_fkey FOREIGN KEY
        (conversation_id) REFERENCES public.conversations(id) ON DELETE CASCADE;
ALTER TABLE ONLY public.deleted_quotes
    ADD CONSTRAINT deleted_quotes_user_id_fkey FOREIGN KEY (user_id) REFERENCES
        public.users(id) ON DELETE CASCADE;
ALTER TABLE ONLY public.exploration_tries
    ADD CONSTRAINT exploration_tries_curiosity_id_fkey FOREIGN KEY (curiosity_id)
        REFERENCES public.curiosities(id) ON DELETE CASCADE;
ALTER TABLE ONLY public.exploration_tries
    ADD CONSTRAINT exploration_tries_exploration_id_fkey FOREIGN KEY
        (exploration_id) REFERENCES public.explorations(id) ON DELETE CASCADE;
ALTER TABLE ONLY public.exploration_tries
    ADD CONSTRAINT exploration_tries_observation_id_fkey FOREIGN KEY
        (observation_id) REFERENCES public.observations(id) ON DELETE SET NULL;
ALTER TABLE ONLY public.exploration_tries
    ADD CONSTRAINT exploration_tries_thought_experiment_id_fkey FOREIGN KEY
        (thought_experiment_id) REFERENCES public.thought_experiments(id);
ALTER TABLE ONLY public.exploration_tries
    ADD CONSTRAINT exploration_tries_user_id_fkey FOREIGN KEY (user_id) REFERENCES
        public.users(id) ON DELETE CASCADE;
ALTER TABLE ONLY public.explorations
    ADD CONSTRAINT explorations_pattern_id_fkey FOREIGN KEY (pattern_id) REFERENCES
        public.patterns(id) ON DELETE CASCADE;
ALTER TABLE ONLY public.explorations
    ADD CONSTRAINT explorations_user_id_fkey FOREIGN KEY (user_id) REFERENCES
        public.users(id) ON DELETE CASCADE;
ALTER TABLE ONLY public.observations
    ADD CONSTRAINT observations_conversation_id_fkey FOREIGN KEY (conversation_id)
        REFERENCES public.conversations(id) ON DELETE CASCADE;
ALTER TABLE ONLY public.observations
    ADD CONSTRAINT observations_life_thread_id_fkey FOREIGN KEY (life_thread_id)
        REFERENCES public.life_threads(id) ON DELETE CASCADE;
ALTER TABLE ONLY public.observations
    ADD CONSTRAINT observations_user_id_fkey FOREIGN KEY (user_id) REFERENCES
        public.users(id) ON DELETE CASCADE;
ALTER TABLE ONLY public.pattern_evidence
    ADD CONSTRAINT pattern_evidence_life_thread_id_fkey FOREIGN KEY
        (life_thread_id) REFERENCES public.life_threads(id) ON DELETE CASCADE;
ALTER TABLE ONLY public.pattern_evidence
    ADD CONSTRAINT pattern_evidence_pattern_id_fkey FOREIGN KEY (pattern_id)
        REFERENCES public.patterns(id) ON DELETE CASCADE;
ALTER TABLE ONLY public.pattern_exclusion_flags
    ADD CONSTRAINT pattern_exclusion_flags_user_id_fkey FOREIGN KEY (user_id)
        REFERENCES public.users(id) ON DELETE CASCADE;
ALTER TABLE ONLY public.pattern_moves
    ADD CONSTRAINT pattern_moves_user_id_fkey FOREIGN KEY (user_id) REFERENCES
        public.users(id) ON DELETE CASCADE;
ALTER TABLE ONLY public.pattern_reactions
    ADD CONSTRAINT pattern_reactions_conversation_id_fkey FOREIGN KEY
        (conversation_id) REFERENCES public.conversations(id) ON DELETE SET NULL;
ALTER TABLE ONLY public.pattern_reactions
    ADD CONSTRAINT pattern_reactions_pattern_id_fkey FOREIGN KEY (pattern_id)
        REFERENCES public.patterns(id) ON DELETE CASCADE;
ALTER TABLE ONLY public.pattern_reactions
    ADD CONSTRAINT pattern_reactions_user_id_fkey FOREIGN KEY (user_id) REFERENCES
        public.users(id) ON DELETE CASCADE;
ALTER TABLE ONLY public.patterns_in_mind
    ADD CONSTRAINT patterns_in_mind_conversation_id_fkey FOREIGN KEY
        (conversation_id) REFERENCES public.conversations(id) ON DELETE CASCADE;
ALTER TABLE ONLY public.patterns_in_mind
    ADD CONSTRAINT patterns_in_mind_pattern_id_fkey FOREIGN KEY (pattern_id)
        REFERENCES public.patterns(id) ON DELETE CASCADE;
ALTER TABLE ONLY public.patterns_never_again
    ADD CONSTRAINT patterns_never_again_user_id_fkey FOREIGN KEY (user_id)
        REFERENCES public.users(id) ON DELETE CASCADE;
ALTER TABLE ONLY public.patterns
    ADD CONSTRAINT patterns_unmatched_entry_id_fkey FOREIGN KEY
        (unmatched_entry_id) REFERENCES public.unmatched_entries(id) ON DELETE SET NULL;
ALTER TABLE ONLY public.patterns
    ADD CONSTRAINT patterns_user_id_fkey FOREIGN KEY (user_id) REFERENCES
        public.users(id) ON DELETE CASCADE;
ALTER TABLE ONLY public.predictions
    ADD CONSTRAINT predictions_outcome_conversation_id_fkey FOREIGN KEY
        (outcome_conversation_id) REFERENCES public.conversations(id) ON DELETE SET
        NULL;
ALTER TABLE ONLY public.predictions
    ADD CONSTRAINT predictions_pattern_id_fkey FOREIGN KEY (pattern_id) REFERENCES
        public.patterns(id) ON DELETE CASCADE;
ALTER TABLE ONLY public.predictions
    ADD CONSTRAINT predictions_user_id_fkey FOREIGN KEY (user_id) REFERENCES
        public.users(id) ON DELETE CASCADE;
"""
OLD_CURIOSITY_SCHEMA = """
ALTER TABLE curiosities ADD COLUMN exploration_id uuid
    REFERENCES explorations(id) ON DELETE CASCADE;
ALTER TABLE curiosities ADD COLUMN source_observation_id uuid
    REFERENCES observations(id) ON DELETE CASCADE;
ALTER TABLE curiosities ADD COLUMN thought_experiment_id uuid
    REFERENCES thought_experiments(id);
ALTER TABLE curiosities ADD COLUMN pattern_id uuid
    REFERENCES patterns(id) ON DELETE CASCADE;
ALTER TABLE curiosities ADD COLUMN prediction_id uuid
    REFERENCES predictions(id) ON DELETE CASCADE;
ALTER TABLE curiosities ADD COLUMN pattern_type_id text;
ALTER TABLE curiosities ADD COLUMN sign_id text;
CREATE INDEX ix_curiosities_exploration_id ON curiosities (exploration_id);
CREATE INDEX ix_curiosities_source_observation_id
    ON curiosities (source_observation_id);
CREATE INDEX ix_curiosities_thought_experiment_id
    ON curiosities (thought_experiment_id);
CREATE INDEX ix_curiosities_pattern_id ON curiosities (pattern_id);
CREATE INDEX ix_curiosities_prediction_id ON curiosities (prediction_id);
ALTER TABLE users ADD COLUMN familiarity text NOT NULL DEFAULT 'new';
ALTER TABLE users ADD COLUMN contested_gathering_enabled boolean NOT NULL
    DEFAULT true;
ALTER TABLE check_in_kinds ADD COLUMN shares_pattern boolean NOT NULL
    DEFAULT false;
ALTER TABLE check_in_kinds ALTER COLUMN shares_pattern DROP DEFAULT;
ALTER TABLE model_calls ADD COLUMN tagging_shape jsonb;
ALTER TABLE eval_model_calls ADD COLUMN tagging_shape jsonb;
"""


def remove_old_rows(connection: sa.Connection) -> None:
    """Remove the rows of the old pipeline that the kept tables still hold.

    Args:
        connection: The migration's database connection.
    """
    connection.execute(
        sa.text("DELETE FROM curiosities WHERE aim = ANY(:aims)"),
        {"aims": list(REMOVED_AIMS)},
    )
    connection.execute(
        sa.text(
            "UPDATE curiosities SET guess_kind = 'open' WHERE guess_kind = 'pattern'"
        )
    )
    connection.execute(
        sa.text(
            "UPDATE reply_plans SET form = jsonb_set(form, '{curiosities}', "
            "(SELECT jsonb_agg(CASE WHEN item->>'guess_kind' = 'pattern' "
            "THEN jsonb_set(item, '{guess_kind}', '\"open\"') ELSE item END "
            "ORDER BY position) FROM jsonb_array_elements(form->'curiosities') "
            "WITH ORDINALITY AS items(item, position))) "
            "WHERE form->'curiosities' @> '[{\"guess_kind\": \"pattern\"}]'"
        )
    )
    connection.execute(
        sa.text(
            "UPDATE users SET settings_changed_in_chat = "
            "settings_changed_in_chat - :setting, settings_changed_by_admin = "
            "settings_changed_by_admin - :setting"
        ),
        {"setting": REMOVED_CHAT_SETTING},
    )
    connection.execute(sa.text("DELETE FROM check_in_kinds WHERE shares_pattern"))
    for table in ("model_calls", "eval_model_calls"):
        connection.execute(
            sa.text(
                f"DELETE FROM {table} WHERE step = ANY(:steps) "
                "OR trace_kind = ANY(:kinds)"
            ),
            {"steps": list(REMOVED_STEPS), "kinds": list(REMOVED_TRACE_KINDS)},
        )
    for table in ("feature_switches", "user_feature_switches"):
        connection.execute(
            sa.text(f"DELETE FROM {table} WHERE feature = ANY(:features)"),
            {"features": list(REMOVED_FEATURES)},
        )


def remove_old_evals(connection: sa.Connection) -> None:
    """Remove the Tagging and Whole-pipeline Evals and the Agenda's cases.

    The two Evals' cases and results go whatever an Admin changed, since the
    Evals are gone; one an Admin edited or archived is logged in full first,
    so the edit isn't silently lost. A run keeps its other Evals. The
    Understanding cases about the Agenda go unless an Admin edited or
    archived one, which is kept and logged.

    Args:
        connection: The migration's database connection.
    """
    evals = {"evals": list(REMOVED_EVALS)}
    changed_by_an_admin = connection.execute(
        sa.text(
            "SELECT key, content::text AS content FROM eval_cases "
            "WHERE eval = ANY(:evals) AND (edited OR archived) ORDER BY key"
        ),
        evals,
    ).all()
    for case in changed_by_an_admin:
        logger.warning(
            "Removed the Eval Case %s with its Eval, which is gone. An Admin "
            "edited or archived it; its content was:\n%s",
            case.key,
            case.content,
        )
    connection.execute(
        sa.text("DELETE FROM eval_case_results WHERE eval = ANY(:evals)"), evals
    )
    connection.execute(
        sa.text("DELETE FROM eval_cases WHERE eval = ANY(:evals)"), evals
    )
    connection.execute(
        sa.text(
            "UPDATE eval_runs SET evals = (SELECT coalesce(jsonb_agg(name), "
            "'[]') FROM jsonb_array_elements_text(evals) AS names(name) "
            "WHERE name <> ALL(:evals)) WHERE evals ?| :evals"
        ),
        evals,
    )
    connection.execute(
        sa.text(
            "UPDATE eval_runs SET cases_snapshot = (SELECT coalesce("
            "jsonb_agg(item), '[]') FROM jsonb_array_elements(cases_snapshot) "
            "AS items(item) WHERE item->>'eval' <> ALL(:evals)) "
            "WHERE jsonb_typeof(cases_snapshot) = 'array'"
        ),
        evals,
    )
    connection.execute(sa.text("DELETE FROM eval_runs WHERE evals = '[]'"))
    for key in REMOVED_UNDERSTANDING_CASES:
        reload_eval_case_unless_edited(connection, key)


def rename_setting(connection: sa.Connection, from_key: str, to_key: str) -> None:
    """Move a stored setting to a new key, keeping its value.

    When both are stored, as after a seed loaded the new key, the value under
    the old key wins, since an Admin may have set it.

    Args:
        connection: The migration's database connection.
        from_key: The key it is stored under now.
        to_key: The key it moves to.
    """
    connection.execute(
        sa.text(
            "DELETE FROM platform_settings WHERE key = :to_key AND EXISTS "
            "(SELECT 1 FROM platform_settings WHERE key = :from_key)"
        ),
        {"from_key": from_key, "to_key": to_key},
    )
    connection.execute(
        sa.text("UPDATE platform_settings SET key = :to_key WHERE key = :from_key"),
        {"from_key": from_key, "to_key": to_key},
    )


def change_settings(connection: sa.Connection) -> None:
    """Remove the old pipeline's settings and prompts, and reload the changed prompts.

    Args:
        connection: The migration's database connection.
    """
    for key, previous_seed_hash in REMOVED_PROMPT_SEED_HASHES.items():
        remove_retired_prompt(connection, key, previous_seed_hash)
    connection.execute(
        sa.text("DELETE FROM platform_settings WHERE key = ANY(:keys)"),
        {"keys": list(REMOVED_SETTINGS)},
    )
    for old_key, new_key in RENAMED_SETTINGS.items():
        rename_setting(connection, old_key, new_key)
    for key, previous_seed_hash in CHANGED_PROMPT_SEED_HASHES.items():
        reload_prompt_unless_edited(connection, key, previous_seed_hash)


def create_new_tables() -> None:
    """Make the Observation and Pattern tables in the Detailed ERD's shape, empty."""
    op.create_table(
        "observations",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "user_id",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column(
            "message_id",
            sa.Uuid(),
            sa.ForeignKey("conversation_messages.id", ondelete="SET NULL"),
            index=True,
        ),
        sa.Column("type", sa.Text(), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("situation", sa.Text()),
        sa.Column("behaviour", sa.Text()),
        sa.Column("thought", sa.Text()),
        sa.Column("emotion", sa.Text()),
        sa.Column("outcome", sa.Text()),
        sa.Column("source_excerpt", sa.Text(), nullable=False),
        sa.Column("embedding", Vector(EMBEDDING_SIZE), nullable=False),
        sa.Column("occurred_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "type IN ('experience', 'behaviour', 'emotion', 'belief', 'value', "
            "'preference', 'intention')",
            name="ck_observations_type",
        ),
    )
    op.create_table(
        "patterns",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "user_id",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("situation", sa.Text(), nullable=False),
        sa.Column("response", sa.Text(), nullable=False),
        sa.Column("reported_outcome", sa.Text()),
        sa.Column("status", sa.Text(), nullable=False),
        sa.Column("embedding", Vector(EMBEDDING_SIZE), nullable=False),
        sa.Column("first_observed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_observed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "status IN ('emerging', 'established', 'faded')",
            name="ck_patterns_status",
        ),
    )
    op.create_table(
        "pattern_evidence",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "pattern_id",
            sa.Uuid(),
            sa.ForeignKey("patterns.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "observation_id",
            sa.Uuid(),
            sa.ForeignKey("observations.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        ),
        sa.Column("stance", sa.Text(), nullable=False),
        sa.Column("reasoning", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint(
            "pattern_id",
            "observation_id",
            name="uq_pattern_evidence_pattern_observation",
        ),
        sa.CheckConstraint(
            "stance IN ('supports', 'contradicts', 'unclear')",
            name="ck_pattern_evidence_stance",
        ),
    )
    op.add_column("curiosities", sa.Column("formulation_id", sa.Uuid()))
    op.add_column("curiosities", sa.Column("knowledge_version_id", sa.Uuid()))


def upgrade() -> None:
    """Remove the old Pattern pipeline and make its new, empty tables."""
    connection = op.get_bind()
    remove_old_rows(connection)
    remove_old_evals(connection)
    change_settings(connection)
    for column in OLD_CURIOSITY_COLUMNS:
        op.drop_column("curiosities", column)
    for table in OLD_TABLES:
        op.drop_table(table)
    op.drop_column("users", "familiarity")
    op.drop_column("users", "contested_gathering_enabled")
    op.drop_column("check_in_kinds", "shares_pattern")
    op.drop_column("model_calls", "tagging_shape")
    op.drop_column("eval_model_calls", "tagging_shape")
    create_new_tables()


def downgrade() -> None:
    """Make the old, empty schema again; removed rows and settings don't come back."""
    op.drop_column("curiosities", "knowledge_version_id")
    op.drop_column("curiosities", "formulation_id")
    op.drop_table("pattern_evidence")
    op.drop_table("patterns")
    op.drop_table("observations")
    connection = op.get_bind()
    connection.exec_driver_sql(OLD_SCHEMA)
    connection.exec_driver_sql(OLD_CURIOSITY_SCHEMA)
    for old_key, new_key in RENAMED_SETTINGS.items():
        rename_setting(connection, new_key, old_key)
