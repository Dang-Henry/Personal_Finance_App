"""SQLAlchemy 2.0 models. Mọi số tiền là BIGINT, đơn vị VND (không có phần lẻ)."""

import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base

INPUT_METHODS = ("voice", "ocr", "text")
PARSED_BY = ("regex", "ai_fallback")
AUTH_PROVIDERS = ("anonymous", "google", "apple")


class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint("monthly_income >= 0", name="income_non_negative"),
        CheckConstraint("savings_goal >= 0", name="savings_non_negative"),
        CheckConstraint("fixed_expenses >= 0", name="fixed_non_negative"),
        CheckConstraint(
            "auth_provider IN ('anonymous','google','apple')", name="auth_provider_valid"
        ),
        # Luôn phải có ít nhất một định danh để tìm lại user.
        CheckConstraint("device_id IS NOT NULL OR email IS NOT NULL", name="has_identity"),
    )

    # `id` là khoá nội bộ ổn định: mọi bảng nghiệp vụ trỏ vào đây, không trỏ vào device_id/email.
    # Nhờ vậy nâng cấp lên Google/Apple chỉ cần điền email + đổi auth_provider.
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    # UUID do app sinh, lưu ở flutter_secure_storage, gửi qua header X-Device-ID.
    device_id: Mapped[str | None] = mapped_column(String(64), unique=True, index=True)
    email: Mapped[str | None] = mapped_column(String(320), unique=True)
    auth_provider: Mapped[str] = mapped_column(
        String(10), nullable=False, server_default="anonymous"
    )
    monthly_income: Mapped[int] = mapped_column(BigInteger, nullable=False, server_default="0")
    savings_goal: Mapped[int] = mapped_column(BigInteger, nullable=False, server_default="0")
    fixed_expenses: Mapped[int] = mapped_column(BigInteger, nullable=False, server_default="0")
    timezone: Mapped[str] = mapped_column(
        String(64), nullable=False, server_default="Asia/Ho_Chi_Minh"
    )
    # Lần cuối lưu thu nhập/chi cố định/tiết kiệm (UTC). NULL = chưa cài đặt. Quỹ tuần chỉ
    # cộng dồn từ tuần đầu tiên được cấu hình trọn vẹn sau mốc này.
    settings_updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    categories: Mapped[list["Category"]] = relationship(back_populates="user")
    transactions: Mapped[list["Transaction"]] = relationship(back_populates="user")
    weekly_reports: Mapped[list["WeeklyReport"]] = relationship(back_populates="user")


class Category(Base):
    __tablename__ = "categories"
    __table_args__ = (
        UniqueConstraint("user_id", "name", name="uq_categories_user_id_name"),
        # NULL không bị UNIQUE bắt trùng, nên cần index riêng cho danh mục hệ thống.
        Index(
            "uq_categories_system_name",
            "name",
            unique=True,
            postgresql_where=text("user_id IS NULL"),
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    # NULL = danh mục hệ thống dùng chung; có giá trị = danh mục riêng của user.
    user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=True
    )
    # Mã ổn định cho danh mục hệ thống (vd "an_uong"); parser trả về code, backend đổi sang id.
    # Danh mục user tự tạo để NULL.
    code: Mapped[str | None] = mapped_column(String(50), unique=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    keywords: Mapped[list[str]] = mapped_column(
        JSONB, nullable=False, server_default=text("'[]'::jsonb")
    )
    is_fixed: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")

    user: Mapped["User | None"] = relationship(back_populates="categories")
    transactions: Mapped[list["Transaction"]] = relationship(back_populates="category")


class Transaction(Base):
    __tablename__ = "transactions"
    __table_args__ = (
        CheckConstraint("amount > 0", name="amount_positive"),
        CheckConstraint("input_method IN ('voice','ocr','text')", name="input_method_valid"),
        CheckConstraint("parsed_by IN ('regex','ai_fallback')", name="parsed_by_valid"),
        CheckConstraint(
            "happiness_score IS NULL OR happiness_score IN (1,2,3)",
            name="happiness_score_valid",
        ),
        CheckConstraint(
            "confidence_score IS NULL OR (confidence_score >= 0 AND confidence_score <= 1)",
            name="confidence_score_range",
        ),
        Index("ix_transactions_user_id_transaction_date", "user_id", "transaction_date"),
    )

    # UUID do client sinh để sync offline không bị trùng (idempotent).
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    amount: Mapped[int] = mapped_column(BigInteger, nullable=False)
    category_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("categories.id", ondelete="SET NULL"), nullable=True
    )
    note: Mapped[str | None] = mapped_column(Text)
    raw_input: Mapped[str | None] = mapped_column(Text)
    input_method: Mapped[str] = mapped_column(String(10), nullable=False)
    # 1 = Hối hận, 2 = Bình thường, 3 = Hạnh phúc; NULL = chưa chấm.
    happiness_score: Mapped[int | None] = mapped_column(SmallInteger)
    parsed_by: Mapped[str] = mapped_column(String(12), nullable=False)
    confidence_score: Mapped[Decimal | None] = mapped_column(Numeric(3, 2))
    transaction_date: Mapped[date] = mapped_column(Date, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    user: Mapped["User"] = relationship(back_populates="transactions")
    category: Mapped["Category | None"] = relationship(back_populates="transactions")


class AiUsageDaily(Base):
    """Số lượt gọi Gemini của mỗi user trong một ngày (giờ VN), để giới hạn chi phí AI."""

    __tablename__ = "ai_usage_daily"
    __table_args__ = (CheckConstraint("calls >= 0", name="calls_non_negative"),)

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    usage_date: Mapped[date] = mapped_column(Date, primary_key=True)
    calls: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")


class WeeklyReport(Base):
    __tablename__ = "weekly_reports"
    __table_args__ = (
        # Job chạy lại không tạo bản trùng.
        UniqueConstraint("user_id", "week_start", name="uq_weekly_reports_user_id_week_start"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    week_start: Mapped[date] = mapped_column(Date, nullable=False)
    # Có thể âm khi vượt quỹ.
    guilt_free_remaining: Mapped[int] = mapped_column(BigInteger, nullable=False)
    anomalies_json: Mapped[list | dict] = mapped_column(
        JSONB, nullable=False, server_default=text("'[]'::jsonb")
    )
    ai_advice_content: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    user: Mapped["User"] = relationship(back_populates="weekly_reports")
