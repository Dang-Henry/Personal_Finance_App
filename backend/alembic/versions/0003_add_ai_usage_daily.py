"""add ai_usage_daily

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-11
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Số lượt gọi Gemini mỗi user mỗi ngày (giờ VN), để giới hạn chi phí AI.
    op.create_table(
        "ai_usage_daily",
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("usage_date", sa.Date(), nullable=False),
        sa.Column("calls", sa.Integer(), server_default="0", nullable=False),
        sa.CheckConstraint("calls >= 0", name="ck_ai_usage_daily_calls_non_negative"),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name="fk_ai_usage_daily_user_id_users", ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("user_id", "usage_date", name="pk_ai_usage_daily"),
    )


def downgrade() -> None:
    op.drop_table("ai_usage_daily")
