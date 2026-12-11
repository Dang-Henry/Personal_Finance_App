from fastapi import APIRouter

from app.api.deps import CurrentUser, DbSession
from app.repositories import user_repository
from app.schemas.budget import UserSettingsIn
from app.schemas.user import UserOut

router = APIRouter(prefix="/users", tags=["users"])


@router.get("/me", response_model=UserOut)
def read_me(user: CurrentUser) -> UserOut:
    """Trả về user của thiết bị; lần đầu gọi sẽ tự tạo user ẩn danh."""
    return UserOut.model_validate(user)


@router.put("/settings", response_model=UserOut)
def update_settings(body: UserSettingsIn, user: CurrentUser, db: DbSession) -> UserOut:
    """Cập nhật thu nhập tháng, chi cố định và mục tiêu tiết kiệm (VND, số nguyên)."""
    updated = user_repository.update_settings(db, user, **body.model_dump())
    return UserOut.model_validate(updated)
