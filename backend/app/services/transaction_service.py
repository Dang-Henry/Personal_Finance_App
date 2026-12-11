"""Nghiệp vụ giao dịch: parse (Regex -> Gemini nếu cần), confirm (lưu DB), liệt kê theo ngày VN."""

import logging
import uuid
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.time import today_vn
from app.models import Transaction, User
from app.repositories import ai_usage_repository, category_repository, transaction_repository
from app.services.ai.fallback_parser import AiUnavailableError, FallbackParser
from app.services.parser.pipeline import ParsedTransaction, Route, parse

logger = logging.getLogger(__name__)

# Thông báo cố định gửi về app; chi tiết lỗi chỉ nằm trong log server.
AI_NOT_CONFIGURED = "AI chưa được bật trên máy chủ. Hãy kiểm tra lại số tiền trước khi lưu."
AI_UNAVAILABLE = "AI tạm thời không xử lý được câu này. Hãy kiểm tra lại số tiền trước khi lưu."
AI_NO_RESULT = "AI không tìm thấy giao dịch nào. Hãy kiểm tra lại số tiền trước khi lưu."
AI_QUOTA_EXCEEDED = (
    "Bạn đã dùng hết {limit} lượt AI hôm nay. Hãy kiểm tra lại số tiền trước khi lưu."
)


class InvalidCategoryError(ValueError):
    pass


class IdConflictError(Exception):
    """Một số id giao dịch đã thuộc về user khác."""

    def __init__(self, ids: list[uuid.UUID]) -> None:
        self.ids = sorted(str(i) for i in ids)
        super().__init__(f"Id giao dịch đã tồn tại cho người dùng khác: {', '.join(self.ids)}")


@dataclass(frozen=True)
class ProposedTransaction:
    amount: int | None
    category_code: str
    category_id: int | None
    note: str
    transaction_date: date
    date_offset_days: int
    confidence_score: float
    parsed_by: str


@dataclass(frozen=True)
class ParseOutcome:
    transactions: list[ProposedTransaction]
    route: Route
    signals: list[str]
    ai_error: str | None


@dataclass(frozen=True)
class ConfirmItem:
    amount: int
    category_id: int
    note: str | None
    transaction_date: date
    parsed_by: str
    confidence_score: float | None = None
    id: uuid.UUID | None = None


def parse_input(
    db: Session,
    user: User,
    raw_input: str,
    input_method: str,
    fallback: FallbackParser | None,
) -> ParseOutcome:
    result = parse(raw_input, input_method=input_method)
    transactions: list[ParsedTransaction] = result.transactions
    route: Route = result.route
    ai_error: str | None = None
    today = today_vn()

    if result.requires_ai_fallback:
        ai_transactions, ai_error = _run_ai_fallback(
            db, user, raw_input, input_method, fallback, today
        )
        if ai_transactions:
            transactions, route = ai_transactions, "ok"
        else:
            route = "ask_user"

    code_to_id = category_repository.system_code_to_id(db)
    proposed = [
        ProposedTransaction(
            amount=t.amount,
            category_code=t.category_code,
            category_id=code_to_id.get(t.category_code),
            note=t.note,
            transaction_date=today + timedelta(days=t.date_offset_days),
            date_offset_days=t.date_offset_days,
            confidence_score=t.confidence_score,
            parsed_by=t.parsed_by,
        )
        for t in transactions
    ]
    return ParseOutcome(proposed, route, result.signals, ai_error)


def _run_ai_fallback(
    db: Session,
    user: User,
    raw_input: str,
    input_method: str,
    fallback: FallbackParser | None,
    today: date,
) -> tuple[list[ParsedTransaction], str | None]:
    """Gọi Gemini nếu được phép. Trả về (giao dịch AI, thông báo lỗi cho app)."""
    if fallback is None:
        logger.warning("AI fallback skipped: GEMINI_API_KEY is not configured")
        return [], AI_NOT_CONFIGURED

    limit = settings.ai_daily_limit_per_user
    if not ai_usage_repository.try_reserve(db, user.id, today, limit=limit):
        logger.info("AI fallback skipped: user %s reached %d calls on %s", user.id, limit, today)
        return [], AI_QUOTA_EXCEEDED.format(limit=limit)

    try:
        ai_transactions = fallback.parse(raw_input, input_method)
    except AiUnavailableError as exc:
        # Chi tiết SDK (mã lỗi, quota, project) chỉ ghi log server, không gửi về app.
        logger.warning("AI fallback failed: %s", exc)
        return [], AI_UNAVAILABLE
    if not ai_transactions:
        return [], AI_NO_RESULT
    return ai_transactions, None


def confirm(
    db: Session, user: User, raw_input: str, input_method: str, items: list[ConfirmItem]
) -> list[Transaction]:
    requested = {i.category_id for i in items}
    unknown = requested - category_repository.usable_ids(db, user.id, requested)
    if unknown:
        raise InvalidCategoryError(f"Danh mục không hợp lệ: {sorted(unknown)}")

    rows = [
        {
            "id": i.id or uuid.uuid4(),
            "user_id": user.id,
            "amount": i.amount,
            "category_id": i.category_id,
            "note": i.note,
            "raw_input": raw_input,
            "input_method": input_method,
            "parsed_by": i.parsed_by,
            "confidence_score": (
                None if i.confidence_score is None else Decimal(str(round(i.confidence_score, 2)))
            ),
            "transaction_date": i.transaction_date,
        }
        for i in items
    ]
    ids = [r["id"] for r in rows]

    # Kiểm trước để báo lỗi sớm; kiểm lại sau khi chèn để bắt trường hợp user khác vừa chèn
    # cùng id. Có xung đột thì rollback cả batch: không lưu dở dang.
    conflicts = transaction_repository.ids_owned_by_others(db, user.id, ids)
    if not conflicts:
        transaction_repository.insert_many(db, rows)
        conflicts = transaction_repository.ids_owned_by_others(db, user.id, ids)
    if conflicts:
        db.rollback()
        raise IdConflictError(conflicts)
    db.commit()
    return transaction_repository.get_many(db, user.id, ids)


def month_range(month: str) -> tuple[date, date]:
    year, mon = (int(p) for p in month.split("-"))
    start = date(year, mon, 1)
    end = date(year + 1, 1, 1) if mon == 12 else date(year, mon + 1, 1)
    return start, end


def delete(db: Session, user: User, transaction_id: uuid.UUID) -> bool:
    """Xoá giao dịch của chính user. False nếu không tồn tại hoặc thuộc user khác."""
    return transaction_repository.delete_owned(db, user.id, transaction_id)


def list_transactions(
    db: Session, user: User, *, day: date | None = None, month: str | None = None
) -> list[Transaction]:
    if day is not None:
        start, end = day, day + timedelta(days=1)
    else:
        start, end = month_range(month or today_vn().strftime("%Y-%m"))
    return transaction_repository.list_between(db, user.id, start, end)
