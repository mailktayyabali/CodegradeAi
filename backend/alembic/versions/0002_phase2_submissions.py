"""phase2_submissions

Revision ID: 0002_phase2_submissions
Revises: 0001_phase1_core
Create Date: 2026-12-24 00:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op
from app.db.base import GUID

revision: str = "0002_phase2_submissions"
down_revision: str | Sequence[str] | None = "0001_phase1_core"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "submissions",
        sa.Column("id", GUID(), nullable=False),
        sa.Column("student_id", GUID(), nullable=False),
        sa.Column("test_id", GUID(), nullable=True),
        sa.Column("problem_id", GUID(), nullable=True),
        sa.Column("language", sa.String(length=32), nullable=False),
        sa.Column("source_code", sa.Text(), nullable=False),
        sa.Column(
            "status",
            sa.Enum("QUEUED", "RUNNING", "FINISHED", name="submission_status", native_enum=False),
            nullable=False,
        ),
        sa.Column(
            "verdict",
            sa.Enum(
                "AC",
                "WA",
                "CE",
                "RE",
                "TLE",
                "MLE",
                "OLE",
                "IE",
                name="verdict",
                native_enum=False,
            ),
            nullable=True,
        ),
        sa.Column("passed_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("total_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("peak_time_ms", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("peak_memory_kb", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("compile_output", sa.Text(), nullable=False, server_default=""),
        sa.Column(
            "comparison_mode",
            sa.Enum(
                "IGNORE_TRAILING_WHITESPACE",
                "EXACT",
                "TOKEN",
                "FLOAT_TOLERANCE",
                name="comparison_mode",
                native_enum=False,
            ),
            nullable=False,
        ),
        sa.Column("float_tolerance", sa.Float(), nullable=False, server_default="1e-6"),
        sa.Column("stop_on_first_fail", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("time_limit_ms", sa.Integer(), nullable=False, server_default="2000"),
        sa.Column("memory_limit_mb", sa.Integer(), nullable=False, server_default="256"),
        sa.Column("retry_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("max_retries", sa.Integer(), nullable=False, server_default="3"),
        sa.Column("last_error", sa.Text(), nullable=True),
        sa.Column("next_retry_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("judged_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["student_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_submissions_created_at", "submissions", ["created_at"], unique=False)
    op.create_index("ix_submissions_problem_id", "submissions", ["problem_id"], unique=False)
    op.create_index("ix_submissions_status", "submissions", ["status"], unique=False)
    op.create_index("ix_submissions_student_id", "submissions", ["student_id"], unique=False)
    op.create_index("ix_submissions_test_id", "submissions", ["test_id"], unique=False)
    op.create_index("ix_submissions_verdict", "submissions", ["verdict"], unique=False)

    op.create_table(
        "submission_case_results",
        sa.Column("id", GUID(), nullable=False),
        sa.Column("submission_id", GUID(), nullable=False),
        sa.Column("test_case_id", GUID(), nullable=True),
        sa.Column("ordinal", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("is_public", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column(
            "verdict",
            sa.Enum(
                "AC",
                "WA",
                "CE",
                "RE",
                "TLE",
                "MLE",
                "OLE",
                "IE",
                name="verdict",
                native_enum=False,
            ),
            nullable=False,
        ),
        sa.Column("time_ms", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("memory_kb", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("actual_output", sa.Text(), nullable=False, server_default=""),
        sa.Column("stderr", sa.Text(), nullable=False, server_default=""),
        sa.ForeignKeyConstraint(["submission_id"], ["submissions.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_submission_case_results_submission_id",
        "submission_case_results",
        ["submission_id"],
        unique=False,
    )
    op.create_index(
        "ix_submission_case_results_test_case_id",
        "submission_case_results",
        ["test_case_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_table("submission_case_results")
    op.drop_table("submissions")
