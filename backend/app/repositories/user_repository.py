from datetime import UTC, datetime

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


def update_settings(
    db: Session, user: User, *, monthly_income: int, fixed_expenses: int, savings_goal: int
) -> User:
    """Lưu thu nhập/chi cố định/tiết kiệm.

    Chỉ đóng dấu settings_updated_at (UTC) ở lần lưu đầu tiên hoặc khi có số thay đổi: app gửi
    lại cài đặt y hệt (vd mỗi lần mở) không được xoá phần cộng dồn của quỹ.
    """
    new = (monthly_income, fixed_expenses, savings_goal)
    old = (user.monthly_income, user.fixed_expenses, user.savings_goal)
    if user.settings_updated_at is None or new != old:
        user.monthly_income, user.fixed_expenses, user.savings_goal = new
        user.settings_updated_at = datetime.now(UTC)
        db.commit()
    return user
