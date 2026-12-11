import uuid
from collections.abc import Sequence
from datetime import date

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.models import Transaction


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
