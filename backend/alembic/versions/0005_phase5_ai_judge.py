"""Phase 5 AI judge evaluations, review flags, and hint audit logs.

Revision ID: 0005_phase5_ai_judge
Revises: 0004_phase4_tests_and_ide
Create Date: 2026-12-30
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

from app.db.base import GUID

revision: str = "0005_phase5_ai_judge"
down_revision: str | None = "0004_phase4_tests_and_ide"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("submissions") as batch_op:
        batch_op.add_column(
            sa.Column("flagged_for_review", sa.Boolean(), nullable=False, server_default=sa.false())
        )
        batch_op.add_column(sa.Column("flag_reason", sa.String(length=120), nullable=True))
        batch_op.create_index("ix_submissions_flagged_for_review", ["flagged_for_review"])

    op.create_table(
        "ai_evaluations",
        sa.Column("id", GUID(), primary_key=True, nullable=False),
        sa.Column(
            "submission_id",
            GUID(),
            sa.ForeignKey("submissions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="PENDING"),
        sa.Column("model_name", sa.String(length=120), nullable=False, server_default=""),
        sa.Column(
            "prompt_version", sa.String(length=64), nullable=False, server_default="ai_judge_v1"
        ),
        sa.Column("assessment", sa.String(length=32), nullable=True),
        sa.Column("score", sa.Float(), nullable=True),
        sa.Column("reasoning", sa.Text(), nullable=False, server_default=""),
        sa.Column("detected_issues", sa.JSON(), nullable=False),
        sa.Column("time_complexity", sa.String(length=64), nullable=False, server_default=""),
        sa.Column("space_complexity", sa.String(length=64), nullable=False, server_default=""),
        sa.Column("quality_notes", sa.Text(), nullable=False, server_default=""),
        sa.Column("confidence", sa.Float(), nullable=True),
        sa.Column(
            "requires_human_review", sa.Boolean(), nullable=False, server_default=sa.false()
        ),
        sa.Column("raw_response", sa.Text(), nullable=False, server_default=""),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("latency_ms", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("attempt_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_ai_evaluations_submission_id", "ai_evaluations", ["submission_id"], unique=True)
    op.create_index("ix_ai_evaluations_status", "ai_evaluations", ["status"])
    op.create_index("ix_ai_evaluations_created_at", "ai_evaluations", ["created_at"])

    op.create_table(
        "ai_hint_logs",
        sa.Column("id", GUID(), primary_key=True, nullable=False),
        sa.Column(
            "student_id",
            GUID(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "test_id",
            GUID(),
            sa.ForeignKey("tests.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "problem_id",
            GUID(),
            sa.ForeignKey("problems.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("model_name", sa.String(length=120), nullable=False, server_default=""),
        sa.Column(
            "prompt_version",
            sa.String(length=64),
            nullable=False,
            server_default="student_hint_v1",
        ),
        sa.Column("hint_text", sa.Text(), nullable=False, server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_ai_hint_logs_student_id", "ai_hint_logs", ["student_id"])
    op.create_index("ix_ai_hint_logs_test_id", "ai_hint_logs", ["test_id"])
    op.create_index("ix_ai_hint_logs_problem_id", "ai_hint_logs", ["problem_id"])
    op.create_index("ix_ai_hint_logs_created_at", "ai_hint_logs", ["created_at"])


def downgrade() -> None:
    op.drop_table("ai_hint_logs")
    op.drop_table("ai_evaluations")
    with op.batch_alter_table("submissions") as batch_op:
        batch_op.drop_index("ix_submissions_flagged_for_review")
        batch_op.drop_column("flag_reason")
        batch_op.drop_column("flagged_for_review")
