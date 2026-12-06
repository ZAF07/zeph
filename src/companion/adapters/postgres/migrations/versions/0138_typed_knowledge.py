"""Knowledge gets per-type fields and links between items.

`knowledge_versions` gains the fields each knowledge type needs for Reflect
and Act: `origins` (construct, mechanism), `reflection_questions` and
`misreadings` (concept), `steps`, `dose`, `signs_its_working` and `obstacles`
(practice), and `not_when` (concept, practice). All are empty on existing
versions. A field set for a type that may not have it is refused: the type is
on `knowledge_items`, which a CHECK constraint cannot read, so two triggers
check it, one when a version is written and one when an item's type changes
(retired versions are left out, so an item can be retyped once its old
version is retired).

`knowledge_links` links a concept (`pairs_with`) or a practice (`targets`) to
a construct or mechanism, by item, so links survive new versions.

The reply's knowledge intro now has one rule per knowledge type. It reloads
only where no Admin edited it (ADR-0029). Understand, Reflect, Act issue 01.

Revision ID: 0138
Revises: 0137
Create Date: 2026-12-05
"""

from collections.abc import Sequence

from alembic import op

from companion.adapters.postgres.prompt_reload import reload_prompt_unless_edited

revision: str = "0138"
down_revision: str | None = "0137"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

PREVIOUS_SEED_HASHES = {
    "reply_knowledge_intro": (
        "b82edf88409d929ba76a9ea40bdd0cc8c4fa03e3b62e68d98fdc9f8add7c9249"
    ),
}

ADD_TYPED_KNOWLEDGE = """
ALTER TABLE knowledge_versions
    ADD COLUMN origins jsonb
        CONSTRAINT origins_is_a_list CHECK (jsonb_typeof(origins) = 'array'),
    ADD COLUMN reflection_questions jsonb
        CONSTRAINT reflection_questions_is_a_list
        CHECK (jsonb_typeof(reflection_questions) = 'array'),
    ADD COLUMN misreadings jsonb
        CONSTRAINT misreadings_is_a_list
        CHECK (jsonb_typeof(misreadings) = 'array'),
    ADD COLUMN steps jsonb
        CONSTRAINT steps_is_a_list CHECK (jsonb_typeof(steps) = 'array'),
    ADD COLUMN dose jsonb
        CONSTRAINT dose_is_an_object CHECK (jsonb_typeof(dose) = 'object'),
    ADD COLUMN signs_its_working text[],
    ADD COLUMN obstacles jsonb
        CONSTRAINT obstacles_is_a_list CHECK (jsonb_typeof(obstacles) = 'array'),
    ADD COLUMN not_when jsonb
        CONSTRAINT not_when_is_a_list CHECK (jsonb_typeof(not_when) = 'array');

CREATE FUNCTION knowledge_fields_fit_type(
    item_type knowledge_item_type, version knowledge_versions
) RETURNS boolean AS $$
    SELECT (version.origins IS NULL OR item_type IN ('construct', 'mechanism'))
        AND (
            (version.reflection_questions IS NULL AND version.misreadings IS NULL)
            OR item_type = 'concept'
        )
        AND (
            (
                version.steps IS NULL
                AND version.dose IS NULL
                AND version.signs_its_working IS NULL
                AND version.obstacles IS NULL
            )
            OR item_type = 'practice'
        )
        AND (version.not_when IS NULL OR item_type IN ('concept', 'practice'));
$$ LANGUAGE sql STABLE;

CREATE FUNCTION check_knowledge_version_fields_fit_type() RETURNS trigger AS $$
BEGIN
    IF NOT knowledge_fields_fit_type(
        (SELECT type FROM knowledge_items WHERE id = NEW.knowledge_item_id), NEW
    ) THEN
        RAISE EXCEPTION 'A knowledge version has a field its item''s type '
            'may not have' USING ERRCODE = 'check_violation';
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER knowledge_version_fields_fit_type
    BEFORE INSERT OR UPDATE ON knowledge_versions
    FOR EACH ROW EXECUTE FUNCTION check_knowledge_version_fields_fit_type();

CREATE FUNCTION check_knowledge_item_type_fits_its_versions() RETURNS trigger AS $$
BEGIN
    IF EXISTS (
        SELECT 1 FROM knowledge_versions stored
        WHERE stored.knowledge_item_id = NEW.id
            AND stored.status <> 'retired'
            AND NOT knowledge_fields_fit_type(NEW.type, stored)
    ) THEN
        RAISE EXCEPTION 'A knowledge item''s versions have fields its new '
            'type may not have' USING ERRCODE = 'check_violation';
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER knowledge_item_type_fits_its_versions
    BEFORE UPDATE OF type ON knowledge_items
    FOR EACH ROW EXECUTE FUNCTION check_knowledge_item_type_fits_its_versions();

CREATE TYPE knowledge_link_kind AS ENUM ('pairs_with', 'targets');

CREATE TABLE knowledge_links (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    from_item_id uuid NOT NULL REFERENCES knowledge_items (id) ON DELETE CASCADE,
    to_item_id uuid NOT NULL REFERENCES knowledge_items (id) ON DELETE CASCADE,
    kind knowledge_link_kind NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (from_item_id, to_item_id, kind),
    CONSTRAINT knowledge_links_join_two_items CHECK (from_item_id <> to_item_id)
);
CREATE INDEX knowledge_links_to_item ON knowledge_links (to_item_id, kind);
"""

DROP_TYPED_KNOWLEDGE = """
DROP TABLE knowledge_links;
DROP TYPE knowledge_link_kind;
DROP TRIGGER knowledge_item_type_fits_its_versions ON knowledge_items;
DROP FUNCTION check_knowledge_item_type_fits_its_versions();
DROP TRIGGER knowledge_version_fields_fit_type ON knowledge_versions;
DROP FUNCTION check_knowledge_version_fields_fit_type();
DROP FUNCTION knowledge_fields_fit_type(knowledge_item_type, knowledge_versions);
ALTER TABLE knowledge_versions
    DROP COLUMN origins,
    DROP COLUMN reflection_questions,
    DROP COLUMN misreadings,
    DROP COLUMN steps,
    DROP COLUMN dose,
    DROP COLUMN signs_its_working,
    DROP COLUMN obstacles,
    DROP COLUMN not_when;
"""


def upgrade() -> None:
    """Add the per-type fields, their checks and the links; reload the intro."""
    op.execute(ADD_TYPED_KNOWLEDGE)
    for key, previous_seed_hash in PREVIOUS_SEED_HASHES.items():
        reload_prompt_unless_edited(op.get_bind(), key, previous_seed_hash)


def downgrade() -> None:
    """Drop the links, the checks and the per-type fields; keep the intro."""
    op.execute(DROP_TYPED_KNOWLEDGE)
