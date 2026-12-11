import uuid
from collections.abc import Sequence
from datetime import date

from sqlalchemy import Date, cast, delete, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.models import Category, Transaction


def insert_many(db: Session, rows: list[dict]) -> None:
    """Chèn giao dịch, bỏ qua id đã tồn tại (app gửi lại khi sync). Không commit: service
    kiểm tra xung đột rồi mới commit hoặc rollback."""
    if rows:
        db.execute(insert(Transaction).values(rows).on_conflict_do_nothing(index_elements=["id"]))


def ids_owned_by_others(
    db: Session, user_id: uuid.UUID, ids: Sequence[uuid.UUID]
) -> list[uuid.UUID]:
    if not ids:
        return []
    return list(
        db.scalars(
            select(Transaction.id).where(Transaction.id.in_(ids), Transaction.user_id != user_id)
        )
    )


def get_many(db: Session, user_id: uuid.UUID, ids: Sequence[uuid.UUID]) -> list[Transaction]:
    found = {
        t.id: t
        for t in db.scalars(
            select(Transaction).where(Transaction.user_id == user_id, Transaction.id.in_(ids))
        )
    }
    return [found[i] for i in dict.fromkeys(ids) if i in found]


def sum_non_fixed_by_week(
    db: Session, user_id: uuid.UUID, start: date, end_exclusive: date
) -> dict[date, int]:
    """Tổng chi ở danh mục không cố định (kể cả chưa phân loại) theo tuần trong [start, end).

    Khoá là Thứ 2 của tuần (date_trunc('week') của Postgres bắt đầu từ Thứ 2).
    """
    monday = cast(func.date_trunc("week", Transaction.transaction_date), Date)
    rows = db.execute(
        select(monday, func.sum(Transaction.amount))
        .select_from(Transaction)
        .outerjoin(Category, Category.id == Transaction.category_id)
        .where(
            Transaction.user_id == user_id,
            Transaction.transaction_date >= start,
            Transaction.transaction_date < end_exclusive,
            func.coalesce(Category.is_fixed, False).is_(False),
        )
        .group_by(monday)
    ).all()
    return {week: int(total) for week, total in rows}


def list_between(
    db: Session, user_id: uuid.UUID, start: date, end_exclusive: date
) -> list[Transaction]:
    return list(
        db.scalars(
            select(Transaction)
            .where(
                Transaction.user_id == user_id,
                Transaction.transaction_date >= start,
                Transaction.transaction_date < end_exclusive,
            )
            .order_by(Transaction.transaction_date.desc(), Transaction.created_at.desc())
        )
    )


def delete_owned(db: Session, user_id: uuid.UUID, transaction_id: uuid.UUID) -> bool:
    """Xoá giao dịch nếu thuộc user. Trả về False khi không có dòng nào khớp."""
    deleted = db.execute(
        delete(Transaction)
        .where(Transaction.id == transaction_id, Transaction.user_id == user_id)
        .returning(Transaction.id)
    ).first()
    db.commit()
    return deleted is not None
