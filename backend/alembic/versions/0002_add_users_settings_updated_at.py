"""add users.settings_updated_at

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-11
"""

import sqlalchemy as sa

from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Lần cuối user lưu thu nhập/chi cố định/tiết kiệm (UTC). NULL = chưa cài đặt.
    op.add_column(
        "users", sa.Column("settings_updated_at", sa.DateTime(timezone=True), nullable=True)
    )
    # User đã nhập số liệu trước migration: coi như cài đặt từ bây giờ. Không dùng created_at,
    # vì như vậy sẽ cộng dồn cả những tuần chưa thật sự có ngân sách.
    op.execute(
        """
        UPDATE users SET settings_updated_at = now()
        WHERE monthly_income <> 0 OR fixed_expenses <> 0 OR savings_goal <> 0
        """
    )


def downgrade() -> None:
    op.drop_column("users", "settings_updated_at")
