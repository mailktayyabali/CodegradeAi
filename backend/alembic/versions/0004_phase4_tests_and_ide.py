"""phase4_tests_and_ide

Revision ID: 0004_phase4_tests_and_ide
Revises: 0003_phase3_problems
Create Date: 2026-12-29 00:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op
from app.db.base import GUID

revision: str = "0004_phase4_tests_and_ide"
down_revision: str | Sequence[str] | None = "0003_phase3_problems"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "tests",
        sa.Column("id", GUID(), nullable=False),
        sa.Column("creator_id", GUID(), nullable=True),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("description", sa.Text(), nullable=False, server_default=""),
        sa.Column("opens_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("closes_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("duration_minutes", sa.Integer(), nullable=False, server_default="60"),
        sa.Column("allowed_languages", sa.JSON(), nullable=False),
        sa.Column(
            "max_submissions_per_problem", sa.Integer(), nullable=False, server_default="20"
        ),
        sa.Column(
            "scoring_mode",
            sa.Enum("PARTIAL", "ALL_OR_NOTHING", name="scoring_mode", native_enum=False),
            nullable=False,
        ),
        sa.Column(
            "aggregation_mode",
            sa.Enum("BEST", "LAST", name="aggregation_mode", native_enum=False),
            nullable=False,
        ),
        sa.Column("wrong_attempt_penalty", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("access_code", sa.String(length=24), nullable=False),
        sa.Column("access_password_hash", sa.String(length=255), nullable=True),
        sa.Column("results_released_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("show_leaderboard", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("show_ai_feedback", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["creator_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_tests_access_code", "tests", ["access_code"], unique=True)
    op.create_index("ix_tests_closes_at", "tests", ["closes_at"], unique=False)
    op.create_index("ix_tests_creator_id", "tests", ["creator_id"], unique=False)
    op.create_index("ix_tests_opens_at", "tests", ["opens_at"], unique=False)

    op.create_table(
        "test_problems",
        sa.Column("id", GUID(), nullable=False),
        sa.Column("test_id", GUID(), nullable=False),
        sa.Column("problem_id", GUID(), nullable=False),
        sa.Column("display_order", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("marks_override", sa.Float(), nullable=True),
        sa.ForeignKeyConstraint(["problem_id"], ["problems.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["test_id"], ["tests.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("test_id", "problem_id", name="uq_test_problem"),
    )
    op.create_index("ix_test_problems_problem_id", "test_problems", ["problem_id"], unique=False)
    op.create_index("ix_test_problems_test_id", "test_problems", ["test_id"], unique=False)

    op.create_table(
        "test_enrollments",
        sa.Column("id", GUID(), nullable=False),
        sa.Column("test_id", GUID(), nullable=False),
        sa.Column("student_id", GUID(), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("auto_submitted", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["student_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["test_id"], ["tests.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("test_id", "student_id", name="uq_test_enrollment"),
    )
    op.create_index(
        "ix_test_enrollments_expires_at", "test_enrollments", ["expires_at"], unique=False
    )
    op.create_index(
        "ix_test_enrollments_student_id", "test_enrollments", ["student_id"], unique=False
    )
    op.create_index("ix_test_enrollments_test_id", "test_enrollments", ["test_id"], unique=False)

    op.create_table(
        "code_drafts",
        sa.Column("id", GUID(), nullable=False),
        sa.Column("student_id", GUID(), nullable=False),
        sa.Column("test_id", GUID(), nullable=False),
        sa.Column("problem_id", GUID(), nullable=False),
        sa.Column("language", sa.String(length=32), nullable=False),
        sa.Column("source_code", sa.Text(), nullable=False, server_default=""),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["problem_id"], ["problems.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["student_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["test_id"], ["tests.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "student_id", "test_id", "problem_id", "language", name="uq_code_draft_key"
        ),
    )
    op.create_index("ix_code_drafts_problem_id", "code_drafts", ["problem_id"], unique=False)
    op.create_index("ix_code_drafts_student_id", "code_drafts", ["student_id"], unique=False)
    op.create_index("ix_code_drafts_test_id", "code_drafts", ["test_id"], unique=False)

    op.create_table(
        "integrity_events",
        sa.Column("id", GUID(), nullable=False),
        sa.Column("test_id", GUID(), nullable=False),
        sa.Column("student_id", GUID(), nullable=False),
        sa.Column("problem_id", GUID(), nullable=True),
        sa.Column(
            "event_type",
            sa.Enum(
                "TAB_HIDDEN",
                "WINDOW_BLUR",
                "PASTE",
                "FULLSCREEN_EXIT",
                name="integrity_event_type",
                native_enum=False,
            ),
            nullable=False,
        ),
        sa.Column("metadata_json", sa.JSON(), nullable=True),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["problem_id"], ["problems.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["student_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["test_id"], ["tests.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_integrity_events_event_type", "integrity_events", ["event_type"], unique=False
    )
    op.create_index(
        "ix_integrity_events_occurred_at", "integrity_events", ["occurred_at"], unique=False
    )
    op.create_index(
        "ix_integrity_events_problem_id", "integrity_events", ["problem_id"], unique=False
    )
    op.create_index(
        "ix_integrity_events_student_id", "integrity_events", ["student_id"], unique=False
    )
    op.create_index(
        "ix_integrity_events_test_id", "integrity_events", ["test_id"], unique=False
    )

    with op.batch_alter_table("submissions") as batch_op:
        batch_op.create_foreign_key(
            "fk_submissions_test_id", "tests", ["test_id"], ["id"], ondelete="SET NULL"
        )
        batch_op.create_foreign_key(
            "fk_submissions_problem_id", "problems", ["problem_id"], ["id"], ondelete="SET NULL"
        )

    with op.batch_alter_table("submission_case_results") as batch_op:
        batch_op.create_foreign_key(
            "fk_submission_case_results_test_case_id",
            "test_cases",
            ["test_case_id"],
            ["id"],
            ondelete="SET NULL",
        )


def downgrade() -> None:
    with op.batch_alter_table("submission_case_results") as batch_op:
        batch_op.drop_constraint("fk_submission_case_results_test_case_id", type_="foreignkey")

    with op.batch_alter_table("submissions") as batch_op:
        batch_op.drop_constraint("fk_submissions_problem_id", type_="foreignkey")
        batch_op.drop_constraint("fk_submissions_test_id", type_="foreignkey")

    op.drop_table("integrity_events")
    op.drop_table("code_drafts")
    op.drop_table("test_enrollments")
    op.drop_table("test_problems")
    op.drop_table("tests")
