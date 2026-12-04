"""Formulations: why a Pattern might happen, grounded in a knowledge version.

Adds `formulations` and `formulation_evidence` of the Detailed ERD
(intelligence-engine issue 04). Beyond the ERD, a Formulation keeps when it
was shared, recognised and rejected, since code sets its status from them: a
rejected Formulation is never reopened. A knowledge version a Formulation
links can't be deleted, so the Formulation can always be traced to it.

`patterns` gets `formulation_checked_at`: when the Formulation step last
looked for a knowledge entry that fits the Pattern. A Pattern nothing fitted
is only looked at again once it has newer evidence or newer knowledge is
published.

`curiosities.formulation_id` and `knowledge_version_id` get their foreign
keys. A Curiosity goes with its Formulation.

Revision ID: 0134
Revises: 0133
Create Date: 2026-12-04
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0134"
down_revision: str | None = "0133"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

CREATE_TABLES = """
CREATE TABLE formulations (
    id uuid PRIMARY KEY,
    user_id uuid NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    pattern_id uuid REFERENCES patterns (id) ON DELETE CASCADE,
    observation_id uuid REFERENCES observations (id) ON DELETE CASCADE,
    knowledge_version_id uuid NOT NULL
        REFERENCES knowledge_versions (id) ON DELETE RESTRICT,
    hypothesis text NOT NULL,
    reasoning text NOT NULL,
    missing_evidence text[] NOT NULL DEFAULT '{}',
    exploration_questions text[] NOT NULL DEFAULT '{}',
    status text NOT NULL,
    shared_at timestamptz,
    recognised_at timestamptz,
    rejected_at timestamptz,
    created_at timestamptz NOT NULL,
    updated_at timestamptz NOT NULL,
    CONSTRAINT ck_formulations_status CHECK (
        status IN (
            'hypothesised', 'exploring', 'supported_and_relevant', 'set_aside'
        )
    ),
    CONSTRAINT ck_formulations_pattern_or_observation CHECK (
        pattern_id IS NOT NULL OR observation_id IS NOT NULL
    )
);
CREATE INDEX ix_formulations_user_id ON formulations (user_id);
CREATE INDEX ix_formulations_pattern_id ON formulations (pattern_id);
CREATE INDEX ix_formulations_observation_id ON formulations (observation_id);
CREATE INDEX ix_formulations_knowledge_version_id
    ON formulations (knowledge_version_id);

CREATE TABLE formulation_evidence (
    id uuid PRIMARY KEY,
    formulation_id uuid NOT NULL REFERENCES formulations (id) ON DELETE CASCADE,
    observation_id uuid NOT NULL REFERENCES observations (id) ON DELETE CASCADE,
    stance text NOT NULL,
    reasoning text NOT NULL,
    created_at timestamptz NOT NULL,
    CONSTRAINT uq_formulation_evidence_formulation_observation
        UNIQUE (formulation_id, observation_id),
    CONSTRAINT ck_formulation_evidence_stance CHECK (
        stance IN ('supports', 'contradicts', 'unclear')
    )
);
CREATE INDEX ix_formulation_evidence_observation_id
    ON formulation_evidence (observation_id);

ALTER TABLE patterns ADD COLUMN formulation_checked_at timestamptz;

ALTER TABLE curiosities
    ADD CONSTRAINT fk_curiosities_formulation_id
        FOREIGN KEY (formulation_id) REFERENCES formulations (id)
        ON DELETE CASCADE,
    ADD CONSTRAINT fk_curiosities_knowledge_version_id
        FOREIGN KEY (knowledge_version_id) REFERENCES knowledge_versions (id)
        ON DELETE SET NULL;
CREATE INDEX ix_curiosities_formulation_id ON curiosities (formulation_id);
CREATE INDEX ix_curiosities_knowledge_version_id
    ON curiosities (knowledge_version_id);
"""

DROP_TABLES = """
DROP INDEX ix_curiosities_knowledge_version_id;
DROP INDEX ix_curiosities_formulation_id;
ALTER TABLE curiosities
    DROP CONSTRAINT fk_curiosities_knowledge_version_id,
    DROP CONSTRAINT fk_curiosities_formulation_id;
ALTER TABLE patterns DROP COLUMN formulation_checked_at;
DROP TABLE formulation_evidence;
DROP TABLE formulations;
"""


def upgrade() -> None:
    """Add Formulations, their evidence and the Curiosity foreign keys."""
    op.execute(CREATE_TABLES)


def downgrade() -> None:
    """Drop Formulations, their evidence and the Curiosity foreign keys."""
    op.execute(DROP_TABLES)
