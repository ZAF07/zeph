"""The knowledge base replaces Knowledge Documents.

Adds the six knowledge base tables of the Detailed ERD (`frameworks`,
`knowledge_items`, `knowledge_versions`, `knowledge_claims`, `sources`,
`claim_evidence`) with the enum values of the knowledge pipeline note. At most
one version of an item is published, and a published version can't be edited,
only retired. `search_vector` is made by Postgres from `search_text`; the
trigger that keeps published versions leaves it out, since a BEFORE UPDATE
trigger sees it before Postgres makes it again.

Drops the Knowledge Document tables and their settings, and reloads the Reply
Plan prompt and the Knowledge intro, which now pick and use knowledge entries,
where no Admin edited them (intelligence-engine issue 02). The Knowledge Eval
cases and the two Understanding cases that used a Knowledge Document reload
where no Admin changed them.

Revision ID: 0132
Revises: 0131
Create Date: 2026-12-04
"""

from collections.abc import Sequence

from alembic import op

from companion.adapters.postgres.eval_case_reload import reload_eval_case_unless_edited
from companion.adapters.postgres.prompt_reload import reload_prompt_unless_edited

revision: str = "0132"
down_revision: str | None = "0131"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

PREVIOUS_SEED_HASHES = {
    "reply_plan_prompt": (
        "820caabcb0044aab603cccb1425e3b60639068bf73396fc473769e701dff9ec3"
    ),
    "reply_knowledge_intro": (
        "9de242b12e0777b81e084a00d20fd2fe12c163211c7dd382189f4ee886ef877f"
    ),
}

RELOADED_EVAL_CASES = (
    "lantern-breath",
    "pebble-practice",
    "knowledge-for-a-reflective-question",
    "no-knowledge-for-a-vent",
)

REMOVED_SETTINGS = (
    "knowledge_chunks_per_reply",
    "knowledge_when_it_helps_model",
    "knowledge_when_it_helps_thinking",
    "knowledge_when_it_helps_prompt",
)

ENUMS = {
    "framework_domain": ("psychology", "philosophy", "mindfulness"),
    "knowledge_item_type": ("construct", "mechanism", "practice", "concept"),
    "knowledge_version_status": ("draft", "published", "retired"),
    "knowledge_claim_type": ("definition", "mechanism", "finding", "limitation"),
    "epistemic_status": (
        "well_established",
        "supported",
        "emerging",
        "contested",
        "theoretical",
    ),
    "claim_evidence_stance": ("supports", "contradicts", "qualifies"),
    "evidence_review_status": ("unreviewed", "reviewed", "rejected"),
    "source_type": (
        "journal_article",
        "review",
        "meta_analysis",
        "book",
        "book_chapter",
        "guideline",
        "website",
    ),
    "source_access_level": ("open", "paywalled", "unknown"),
    "source_publication_status": ("published", "preprint", "retracted"),
}

CREATE_TABLES = """
CREATE TABLE frameworks (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    slug text NOT NULL UNIQUE,
    name text NOT NULL,
    domain framework_domain NOT NULL,
    description text NOT NULL DEFAULT '',
    purpose text NOT NULL DEFAULT '',
    limitations text NOT NULL DEFAULT '',
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE knowledge_items (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    framework_id uuid REFERENCES frameworks (id) ON DELETE SET NULL,
    slug text NOT NULL UNIQUE,
    name text NOT NULL,
    type knowledge_item_type NOT NULL,
    is_active boolean NOT NULL DEFAULT true,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE knowledge_versions (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    knowledge_item_id uuid NOT NULL
        REFERENCES knowledge_items (id) ON DELETE CASCADE,
    version integer NOT NULL CHECK (version >= 1),
    definition text NOT NULL,
    explanation text NOT NULL,
    mechanism text,
    components jsonb NOT NULL DEFAULT '[]',
    indicators jsonb NOT NULL DEFAULT '[]',
    applicability text[] NOT NULL DEFAULT '{}',
    limitations text[] NOT NULL DEFAULT '{}',
    aliases text[] NOT NULL DEFAULT '{}',
    content jsonb NOT NULL DEFAULT '{}',
    search_text text NOT NULL,
    search_vector tsvector NOT NULL
        GENERATED ALWAYS AS (to_tsvector('english', search_text)) STORED,
    embedding vector(384) NOT NULL,
    embedding_model text NOT NULL,
    status knowledge_version_status NOT NULL DEFAULT 'draft',
    reviewed_by text,
    reviewed_at timestamptz,
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (knowledge_item_id, version),
    CONSTRAINT published_versions_are_reviewed CHECK (
        status <> 'published'
        OR (reviewed_by IS NOT NULL AND reviewed_at IS NOT NULL)
    )
);

CREATE UNIQUE INDEX knowledge_versions_one_published_per_item
    ON knowledge_versions (knowledge_item_id) WHERE status = 'published';
CREATE INDEX knowledge_versions_search_vector
    ON knowledge_versions USING gin (search_vector);
CREATE INDEX knowledge_versions_embedding
    ON knowledge_versions USING hnsw (embedding vector_cosine_ops);

CREATE TABLE knowledge_claims (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    knowledge_version_id uuid NOT NULL
        REFERENCES knowledge_versions (id) ON DELETE CASCADE,
    type knowledge_claim_type NOT NULL,
    statement text NOT NULL,
    scope text NOT NULL DEFAULT '',
    epistemic_status epistemic_status NOT NULL,
    limitations text[] NOT NULL DEFAULT '{}',
    created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX knowledge_claims_version ON knowledge_claims (knowledge_version_id);

CREATE TABLE sources (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    title text NOT NULL,
    authors text[] NOT NULL DEFAULT '{}',
    publication_year integer NOT NULL,
    type source_type NOT NULL,
    doi text UNIQUE,
    url text NOT NULL,
    publisher text NOT NULL DEFAULT '',
    access_level source_access_level NOT NULL DEFAULT 'unknown',
    publication_status source_publication_status NOT NULL DEFAULT 'published',
    metadata jsonb NOT NULL DEFAULT '{}',
    retrieved_at timestamptz NOT NULL DEFAULT now(),
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE claim_evidence (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    claim_id uuid NOT NULL REFERENCES knowledge_claims (id) ON DELETE CASCADE,
    source_id uuid NOT NULL REFERENCES sources (id) ON DELETE RESTRICT,
    stance claim_evidence_stance NOT NULL,
    source_locator text NOT NULL DEFAULT '',
    evidence_summary text NOT NULL DEFAULT '',
    source_excerpt text,
    review_status evidence_review_status NOT NULL DEFAULT 'unreviewed',
    created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX claim_evidence_claim ON claim_evidence (claim_id);
CREATE INDEX claim_evidence_source ON claim_evidence (source_id);

CREATE FUNCTION keep_published_knowledge_versions() RETURNS trigger AS $$
BEGIN
    IF OLD.status = 'published' AND (
        NEW.status NOT IN ('published', 'retired')
        OR to_jsonb(NEW) - 'status' - 'search_vector'
            IS DISTINCT FROM to_jsonb(OLD) - 'status' - 'search_vector'
    ) THEN
        RAISE EXCEPTION 'A published knowledge version is never edited; '
            'add a new version and retire this one';
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER knowledge_versions_published_are_kept
    BEFORE UPDATE ON knowledge_versions
    FOR EACH ROW EXECUTE FUNCTION keep_published_knowledge_versions();
"""

DROP_TABLES = """
DROP TABLE claim_evidence;
DROP TABLE sources;
DROP TABLE knowledge_claims;
DROP TABLE knowledge_versions;
DROP FUNCTION keep_published_knowledge_versions();
DROP TABLE knowledge_items;
DROP TABLE frameworks;
"""

RECREATE_KNOWLEDGE_DOCUMENTS = """
CREATE TABLE knowledge_documents (
    id uuid PRIMARY KEY,
    title text NOT NULL,
    source text NOT NULL,
    tradition text NOT NULL,
    file_name text NOT NULL,
    file_type text NOT NULL,
    content bytea NOT NULL,
    status text NOT NULL,
    failure_reason text,
    created_at timestamptz NOT NULL,
    text text,
    text_edited boolean NOT NULL DEFAULT false,
    when_it_helps text NOT NULL DEFAULT ''
);
CREATE TABLE knowledge_chunks (
    id uuid PRIMARY KEY,
    document_id uuid NOT NULL REFERENCES knowledge_documents (id) ON DELETE CASCADE,
    position integer NOT NULL,
    text text NOT NULL,
    embedding vector(384) NOT NULL
);
CREATE INDEX ix_knowledge_chunks_document_id ON knowledge_chunks (document_id);
CREATE INDEX knowledge_chunks_embedding ON knowledge_chunks
    USING hnsw (embedding vector_cosine_ops);
"""


def upgrade() -> None:
    """Add the knowledge base, drop Knowledge Documents, reload what changed."""
    for name, values in ENUMS.items():
        labels = ", ".join(f"'{value}'" for value in values)
        op.execute(f"CREATE TYPE {name} AS ENUM ({labels})")
    op.execute(CREATE_TABLES)
    op.execute("DROP TABLE knowledge_chunks")
    op.execute("DROP TABLE knowledge_documents")
    removed = ", ".join(f"'{key}'" for key in REMOVED_SETTINGS)
    op.execute(f"DELETE FROM platform_settings WHERE key IN ({removed})")
    for key, previous_seed_hash in PREVIOUS_SEED_HASHES.items():
        reload_prompt_unless_edited(op.get_bind(), key, previous_seed_hash)
    for case_key in RELOADED_EVAL_CASES:
        reload_eval_case_unless_edited(op.get_bind(), case_key)


def downgrade() -> None:
    """Drop the knowledge base and bring back empty Knowledge Document tables."""
    op.execute(DROP_TABLES)
    for name in ENUMS:
        op.execute(f"DROP TYPE {name}")
    op.execute(RECREATE_KNOWLEDGE_DOCUMENTS)
