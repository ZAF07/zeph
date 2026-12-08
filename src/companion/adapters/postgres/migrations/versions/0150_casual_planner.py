"""The Reply Plan becomes the Casual Planner.

A rename with no change in what it does (conversation-director issue 01,
ADR-0044): `reply_plans` becomes `casual_plans` (with its indexes,
constraints and sequence), `check_ins.learning_aim_reply_plan_id` becomes
`learning_aim_casual_plan_id`, each Model Call Log's `reply_plan_shape`
becomes `casual_plan_shape` and its `reply_plan` step becomes
`casual_planner`. The prompt, model and thinking settings move to their new
keys with whatever value is stored, so an Admin's edit is kept, and so do the
keys in Eval runs' settings and variants. The prompt is then reloaded, for
its new wording, where no Admin edited it.

Revision ID: 0150
Revises: 0149
Create Date: 2026-12-08
"""

from collections.abc import Sequence
from dataclasses import dataclass

from alembic import op
from sqlalchemy import text

from companion.adapters.postgres.prompt_reload import reload_prompt_unless_edited

revision: str = "0150"
down_revision: str | None = "0149"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

PREVIOUS_SEED_HASHES = {
    "casual_planner_prompt": (
        "ebf0fb98087f7a08a36113aef9521c316dc7d3960b6b0fdb188347b35c1ade55"
    ),
}
SETTING_KEY_COLUMNS = (
    ("eval_runs", "settings_snapshot"),
    ("eval_variants", "setting_overrides"),
)
MODEL_CALL_TABLES = ("model_calls", "eval_model_calls")


@dataclass(frozen=True)
class PlannerNames:
    """The names the Reply Plan's things have on one side of the migration."""

    table: str
    check_in_column: str
    shape_column: str
    step: str
    setting_keys: tuple[str, str, str]


REPLY_PLAN = PlannerNames(
    table="reply_plans",
    check_in_column="learning_aim_reply_plan_id",
    shape_column="reply_plan_shape",
    step="reply_plan",
    setting_keys=("reply_plan_prompt", "reply_plan_model", "reply_plan_thinking"),
)
CASUAL_PLANNER = PlannerNames(
    table="casual_plans",
    check_in_column="learning_aim_casual_plan_id",
    shape_column="casual_plan_shape",
    step="casual_planner",
    setting_keys=(
        "casual_planner_prompt",
        "casual_planner_model",
        "casual_planner_thinking",
    ),
)

RENAME_BY_PREFIX = """
DO $$
DECLARE item record;
BEGIN
    FOR item IN
        SELECT c.conname AS name, t.relname AS table_name
        FROM pg_constraint c JOIN pg_class t ON t.oid = c.conrelid
        WHERE starts_with(c.conname, '{old}')
    LOOP
        EXECUTE format('ALTER TABLE %I RENAME CONSTRAINT %I TO %I',
            item.table_name, item.name, replace(item.name, '{old}', '{new}'));
    END LOOP;
    FOR item IN
        SELECT relname AS name,
            CASE relkind WHEN 'S' THEN 'SEQUENCE' ELSE 'INDEX' END AS kind
        FROM pg_class
        WHERE relkind IN ('i', 'S') AND starts_with(relname, '{old}')
    LOOP
        EXECUTE format('ALTER %s %I RENAME TO %I',
            item.kind, item.name, replace(item.name, '{old}', '{new}'));
    END LOOP;
END $$
"""


def rename_by_prefix(old: str, new: str) -> None:
    """Rename every constraint, index and sequence whose name starts with `old`.

    Args:
        old: The prefix the names start with now; plain lowercase letters
            and underscores.
        new: The prefix they get instead.
    """
    op.execute(RENAME_BY_PREFIX.format(old=old, new=new))


def rename_planner_names(old: PlannerNames, new: PlannerNames) -> None:
    """Rename the table, columns, Model Call Log steps and setting keys.

    Args:
        old: The names as they are now.
        new: The names they get.
    """
    connection = op.get_bind()
    op.rename_table(old.table, new.table)
    rename_by_prefix(old.table, new.table)
    rename_by_prefix(f"ix_{old.table}", f"ix_{new.table}")
    op.alter_column(
        "check_ins", old.check_in_column, new_column_name=new.check_in_column
    )
    rename_by_prefix(
        f"check_ins_{old.check_in_column}", f"check_ins_{new.check_in_column}"
    )
    for table in MODEL_CALL_TABLES:
        op.alter_column(table, old.shape_column, new_column_name=new.shape_column)
        connection.execute(
            text(f"UPDATE {table} SET step = :new WHERE step = :old"),
            {"new": new.step, "old": old.step},
        )
    for old_key, new_key in zip(old.setting_keys, new.setting_keys, strict=True):
        connection.execute(
            text("UPDATE platform_settings SET key = :new WHERE key = :old"),
            {"new": new_key, "old": old_key},
        )
        for table, column in SETTING_KEY_COLUMNS:
            connection.execute(
                text(
                    f"UPDATE {table} SET {column} = ({column} - CAST(:old AS text)) "
                    "|| jsonb_build_object(CAST(:new AS text), "
                    f"{column} -> CAST(:old AS text)) "
                    f"WHERE {column} ? CAST(:old AS text)"
                ),
                {"new": new_key, "old": old_key},
            )


def upgrade() -> None:
    """Rename the Reply Plan to the Casual Planner; reload its prompt if unedited."""
    rename_planner_names(REPLY_PLAN, CASUAL_PLANNER)
    for key, previous_seed_hash in PREVIOUS_SEED_HASHES.items():
        reload_prompt_unless_edited(op.get_bind(), key, previous_seed_hash)


def downgrade() -> None:
    """Rename the Casual Planner back to the Reply Plan."""
    rename_planner_names(CASUAL_PLANNER, REPLY_PLAN)
