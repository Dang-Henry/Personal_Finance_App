from fastapi import APIRouter

from app.api.deps import CurrentUser
from app.schemas.user import UserOut

router = APIRouter(prefix="/users", tags=["users"])


@router.get("/me", response_model=UserOut)
def read_me(user: CurrentUser) -> UserOut:
    """Trả về user của thiết bị; lần đầu gọi sẽ tự tạo user ẩn danh."""
    return UserOut.model_validate(user)
