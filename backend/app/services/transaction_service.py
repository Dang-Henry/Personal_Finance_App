"""Nghiệp vụ giao dịch: parse (Regex -> Gemini nếu cần), confirm (lưu DB), liệt kê theo ngày VN."""

import logging
import uuid
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from app.models import Transaction, User
from app.repositories import category_repository, transaction_repository
from app.services.ai.fallback_parser import AiUnavailableError, FallbackParser
from app.services.parser.pipeline import ParsedTransaction, Route, parse

logger = logging.getLogger(__name__)

# Thông báo cố định gửi về app; chi tiết lỗi chỉ nằm trong log server.
AI_NOT_CONFIGURED = "AI chưa được bật trên máy chủ. Hãy kiểm tra lại số tiền trước khi lưu."
AI_UNAVAILABLE = "AI tạm thời không xử lý được câu này. Hãy kiểm tra lại số tiền trước khi lưu."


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


def today_for(user: User) -> date:
    return datetime.now(ZoneInfo(user.timezone)).date()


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

    if result.requires_ai_fallback:
        if fallback is None:
            logger.warning("AI fallback skipped: GEMINI_API_KEY is not configured")
            route, ai_error = "ask_user", AI_NOT_CONFIGURED
        else:
            try:
                ai_transactions = fallback.parse(raw_input, input_method)
            except AiUnavailableError as exc:
                # Chi tiết SDK (mã lỗi, quota, project) chỉ ghi log server, không gửi về app.
                logger.warning("AI fallback failed: %s", exc)
                route, ai_error = "ask_user", AI_UNAVAILABLE
            else:
                if ai_transactions:
                    transactions, route = ai_transactions, "ok"
                else:
                    route, ai_error = "ask_user", "AI không tìm thấy giao dịch nào"

    code_to_id = category_repository.system_code_to_id(db)
    today = today_for(user)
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


def list_transactions(
    db: Session, user: User, *, day: date | None = None, month: str | None = None
) -> list[Transaction]:
    if day is not None:
        start, end = day, day + timedelta(days=1)
    else:
        start, end = month_range(month or today_for(user).strftime("%Y-%m"))
    return transaction_repository.list_between(db, user.id, start, end)
