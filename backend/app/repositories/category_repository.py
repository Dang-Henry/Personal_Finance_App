import uuid

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.models import Category


def system_code_to_id(db: Session) -> dict[str, int]:
    rows = db.execute(
        select(Category.code, Category.id).where(
            Category.user_id.is_(None), Category.code.is_not(None)
        )
    ).all()
    return {code: id_ for code, id_ in rows}


def usable_ids(db: Session, user_id: uuid.UUID, ids: set[int]) -> set[int]:
    """Các id trong `ids` mà user được dùng: danh mục hệ thống hoặc của chính user."""
    if not ids:
        return set()
    return set(
        db.scalars(
            select(Category.id).where(
                Category.id.in_(ids),
                or_(Category.user_id.is_(None), Category.user_id == user_id),
            )
        )
    )


def list_usable(db: Session, user_id: uuid.UUID) -> list[Category]:
    """Danh mục hệ thống (trước) và danh mục riêng của user (sau), theo id."""
    return list(
        db.scalars(
            select(Category)
            .where(or_(Category.user_id.is_(None), Category.user_id == user_id))
            .order_by(Category.user_id.is_not(None), Category.id)
        )
    )
