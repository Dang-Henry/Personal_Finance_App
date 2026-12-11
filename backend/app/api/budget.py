from fastapi import APIRouter

from app.api.deps import CurrentUser, DbSession
from app.schemas.budget import BudgetSummaryOut
from app.services import budget

router = APIRouter(prefix="/budget", tags=["budget"])


@router.get("/summary", response_model=BudgetSummaryOut)
def budget_summary(user: CurrentUser, db: DbSession) -> BudgetSummaryOut:
    """Quỹ Tiêu không áy náy của tuần hiện tại (Thứ 2 – Chủ nhật, luôn theo giờ VN)."""
    return BudgetSummaryOut.model_validate(budget.get_summary(db, user))
