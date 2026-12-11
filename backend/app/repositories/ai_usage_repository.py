import uuid
from datetime import date

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.models import AiUsageDaily


def try_reserve(db: Session, user_id: uuid.UUID, day: date, *, limit: int) -> bool:
    """Giữ 1 lượt gọi AI cho user trong ngày; False nếu đã đủ `limit` lượt.

    Một câu INSERT ... ON CONFLICT DO UPDATE ... WHERE calls < limit: atomic, nên hai request
    đồng thời không vượt hạn mức.
    """
    # Nhánh INSERT luôn cho lượt đầu tiên, nên limit <= 0 (tắt AI) phải chặn từ đây.
    if limit <= 0:
        return False
    stmt = insert(AiUsageDaily).values(user_id=user_id, usage_date=day, calls=1)
    stmt = stmt.on_conflict_do_update(
        index_elements=[AiUsageDaily.user_id, AiUsageDaily.usage_date],
        set_={"calls": AiUsageDaily.calls + 1},
        where=AiUsageDaily.calls < limit,
    ).returning(AiUsageDaily.calls)
    reserved = db.execute(stmt).first() is not None
    db.commit()
    return reserved


def used_on(db: Session, user_id: uuid.UUID, day: date) -> int:
    calls = db.scalar(
        select(AiUsageDaily.calls).where(
            AiUsageDaily.user_id == user_id, AiUsageDaily.usage_date == day
        )
    )
    return calls or 0
