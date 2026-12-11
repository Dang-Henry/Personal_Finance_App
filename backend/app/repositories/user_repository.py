from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import User


def get_by_device_id(db: Session, device_id: str) -> User | None:
    return db.scalar(select(User).where(User.device_id == device_id))


def create_anonymous(db: Session, device_id: str) -> User:
    """Tạo user ẩn danh. Nếu hai request đồng thời cùng device_id, trả về user đã được tạo."""
    user = User(device_id=device_id, auth_provider="anonymous")
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        existing = get_by_device_id(db, device_id)
        if existing is None:
            raise
        return existing
    return user
