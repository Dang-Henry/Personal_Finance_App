"""initial schema

Revision ID: 0001
Revises:
Create Date: 2026-12-11
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("device_id", sa.String(64), nullable=True),
        sa.Column("email", sa.String(320), nullable=True),
        sa.Column("auth_provider", sa.String(10), server_default="anonymous", nullable=False),
        sa.Column("monthly_income", sa.BigInteger(), server_default="0", nullable=False),
        sa.Column("savings_goal", sa.BigInteger(), server_default="0", nullable=False),
        sa.Column("fixed_expenses", sa.BigInteger(), server_default="0", nullable=False),
        sa.Column("timezone", sa.String(64), server_default="Asia/Ho_Chi_Minh", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("monthly_income >= 0", name="ck_users_income_non_negative"),
        sa.CheckConstraint("savings_goal >= 0", name="ck_users_savings_non_negative"),
        sa.CheckConstraint("fixed_expenses >= 0", name="ck_users_fixed_non_negative"),
        sa.CheckConstraint(
            "auth_provider IN ('anonymous','google','apple')",
            name="ck_users_auth_provider_valid",
        ),
        sa.CheckConstraint(
            "device_id IS NOT NULL OR email IS NOT NULL", name="ck_users_has_identity"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_users"),
        sa.UniqueConstraint("email", name="uq_users_email"),
    )
    # Một unique index đủ cho cả ràng buộc duy nhất lẫn tra cứu theo device_id.
    op.create_index("ix_users_device_id", "users", ["device_id"], unique=True)

    op.create_table(
        "categories",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("code", sa.String(50), nullable=True),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("keywords", postgresql.JSONB(), server_default=sa.text("'[]'::jsonb"), nullable=False),
        sa.Column("is_fixed", sa.Boolean(), server_default="false", nullable=False),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name="fk_categories_user_id_users", ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_categories"),
        sa.UniqueConstraint("user_id", "name", name="uq_categories_user_id_name"),
        sa.UniqueConstraint("code", name="uq_categories_code"),
    )
    op.create_index(
        "uq_categories_system_name",
        "categories",
        ["name"],
        unique=True,
        postgresql_where=sa.text("user_id IS NULL"),
    )

    op.create_table(
        "transactions",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("amount", sa.BigInteger(), nullable=False),
        sa.Column("category_id", sa.Integer(), nullable=True),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("raw_input", sa.Text(), nullable=True),
        sa.Column("input_method", sa.String(10), nullable=False),
        sa.Column("happiness_score", sa.SmallInteger(), nullable=True),
        sa.Column("parsed_by", sa.String(12), nullable=False),
        sa.Column("confidence_score", sa.Numeric(3, 2), nullable=True),
        sa.Column("transaction_date", sa.Date(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("amount > 0", name="ck_transactions_amount_positive"),
        sa.CheckConstraint(
            "input_method IN ('voice','ocr','text')", name="ck_transactions_input_method_valid"
        ),
        sa.CheckConstraint(
            "parsed_by IN ('regex','ai_fallback')", name="ck_transactions_parsed_by_valid"
        ),
        sa.CheckConstraint(
            "happiness_score IS NULL OR happiness_score IN (1,2,3)",
            name="ck_transactions_happiness_score_valid",
        ),
        sa.CheckConstraint(
            "confidence_score IS NULL OR (confidence_score >= 0 AND confidence_score <= 1)",
            name="ck_transactions_confidence_score_range",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name="fk_transactions_user_id_users", ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["category_id"],
            ["categories.id"],
            name="fk_transactions_category_id_categories",
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_transactions"),
    )
    op.create_index(
        "ix_transactions_user_id_transaction_date",
        "transactions",
        ["user_id", "transaction_date"],
    )

    op.create_table(
        "weekly_reports",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("week_start", sa.Date(), nullable=False),
        sa.Column("guilt_free_remaining", sa.BigInteger(), nullable=False),
        sa.Column("anomalies_json", postgresql.JSONB(), server_default=sa.text("'[]'::jsonb"), nullable=False),
        sa.Column("ai_advice_content", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name="fk_weekly_reports_user_id_users", ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_weekly_reports"),
        sa.UniqueConstraint("user_id", "week_start", name="uq_weekly_reports_user_id_week_start"),
    )


def downgrade() -> None:
    op.drop_table("weekly_reports")
    op.drop_index("ix_transactions_user_id_transaction_date", table_name="transactions")
    op.drop_table("transactions")
    op.drop_index("uq_categories_system_name", table_name="categories")
    op.drop_table("categories")
    op.drop_index("ix_users_device_id", table_name="users")
    op.drop_table("users")
