from fastapi import APIRouter

from app.api.deps import CurrentUser, DbSession
from app.repositories import category_repository
from app.schemas.category import CategoryOut

router = APIRouter(prefix="/categories", tags=["categories"])


@router.get("", response_model=list[CategoryOut])
def list_categories(user: CurrentUser, db: DbSession) -> list[CategoryOut]:
    """Danh mục user được dùng: danh mục hệ thống trước, rồi danh mục riêng của user."""
    return [CategoryOut.model_validate(c) for c in category_repository.list_usable(db, user.id)]
