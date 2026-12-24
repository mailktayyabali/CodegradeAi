"""phase3_problems

Revision ID: 0003_phase3_problems
Revises: 0002_phase2_submissions
Create Date: 2026-12-24 00:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op
from app.db.base import GUID

revision: str = "0003_phase3_problems"
down_revision: str | Sequence[str] | None = "0002_phase2_submissions"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "problems",
        sa.Column("id", GUID(), nullable=False),
        sa.Column("author_id", GUID(), nullable=True),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("slug", sa.String(length=220), nullable=False),
        sa.Column("statement_md", sa.Text(), nullable=False),
        sa.Column("input_format_md", sa.Text(), nullable=False, server_default=""),
        sa.Column("output_format_md", sa.Text(), nullable=False, server_default=""),
        sa.Column("constraints_md", sa.Text(), nullable=False, server_default=""),
        sa.Column(
            "difficulty",
            sa.Enum("EASY", "MEDIUM", "HARD", name="problem_difficulty", native_enum=False),
            nullable=False,
        ),
        sa.Column("tags", sa.JSON(), nullable=False),
        sa.Column("time_limit_ms", sa.Integer(), nullable=False, server_default="2000"),
        sa.Column("memory_limit_mb", sa.Integer(), nullable=False, server_default="256"),
        sa.Column("total_marks", sa.Float(), nullable=False, server_default="100.0"),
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
        sa.Column(
            "count_public_in_score", sa.Boolean(), nullable=False, server_default=sa.text("true")
        ),
        sa.Column(
            "stop_on_first_fail", sa.Boolean(), nullable=False, server_default=sa.text("true")
        ),
        sa.Column("ai_weight_percent", sa.Integer(), nullable=False, server_default="20"),
        sa.Column("judge_marking_notes", sa.Text(), nullable=False, server_default=""),
        sa.Column(
            "status",
            sa.Enum("DRAFT", "PUBLISHED", "ARCHIVED", name="problem_status", native_enum=False),
            nullable=False,
        ),
        sa.Column("reference_verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["author_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_problems_author_id", "problems", ["author_id"], unique=False)
    op.create_index("ix_problems_created_at", "problems", ["created_at"], unique=False)
    op.create_index("ix_problems_difficulty", "problems", ["difficulty"], unique=False)
    op.create_index("ix_problems_slug", "problems", ["slug"], unique=True)
    op.create_index("ix_problems_status", "problems", ["status"], unique=False)

    op.create_table(
        "problem_starter_codes",
        sa.Column("id", GUID(), nullable=False),
        sa.Column("problem_id", GUID(), nullable=False),
        sa.Column("language", sa.String(length=32), nullable=False),
        sa.Column("code", sa.Text(), nullable=False, server_default=""),
        sa.ForeignKeyConstraint(["problem_id"], ["problems.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("problem_id", "language", name="uq_starter_problem_language"),
    )
    op.create_index(
        "ix_problem_starter_codes_problem_id",
        "problem_starter_codes",
        ["problem_id"],
        unique=False,
    )

    op.create_table(
        "test_cases",
        sa.Column("id", GUID(), nullable=False),
        sa.Column("problem_id", GUID(), nullable=False),
        sa.Column("ordinal", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("is_public", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("weight", sa.Float(), nullable=False, server_default="1.0"),
        sa.Column("input_text", sa.Text(), nullable=False, server_default=""),
        sa.Column("expected_output_text", sa.Text(), nullable=False, server_default=""),
        sa.Column("explanation", sa.Text(), nullable=False, server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["problem_id"], ["problems.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_test_cases_is_public", "test_cases", ["is_public"], unique=False)
    op.create_index("ix_test_cases_problem_id", "test_cases", ["problem_id"], unique=False)

    op.create_table(
        "reference_solutions",
        sa.Column("id", GUID(), nullable=False),
        sa.Column("problem_id", GUID(), nullable=False),
        sa.Column("language", sa.String(length=32), nullable=False),
        sa.Column("source_code", sa.Text(), nullable=False),
        sa.Column(
            "last_verified_verdict",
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
        sa.Column("verification_report_json", sa.JSON(), nullable=True),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["problem_id"], ["problems.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("problem_id"),
    )
    op.create_index(
        "ix_reference_solutions_problem_id",
        "reference_solutions",
        ["problem_id"],
        unique=True,
    )


def downgrade() -> None:
    op.drop_table("reference_solutions")
    op.drop_table("test_cases")
    op.drop_table("problem_starter_codes")
    op.drop_table("problems")
