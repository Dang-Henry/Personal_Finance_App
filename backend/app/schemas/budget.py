from datetime import date

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.transaction import MAX_AMOUNT


class UserSettingsIn(BaseModel):
    monthly_income: int = Field(ge=0, le=MAX_AMOUNT, strict=True)
    fixed_expenses: int = Field(ge=0, le=MAX_AMOUNT, strict=True)
    savings_goal: int = Field(ge=0, le=MAX_AMOUNT, strict=True)


class BudgetSummaryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    week_start: date
    week_end: date
    weekly_guilt_free: int
    plan_exceeds_income: bool
    carry_over: int
    available: int
    spent: int
    remaining: int
    is_over_budget: bool
    last_week_spent: int
    last_week_available: int | None = Field(
        description="Hạn mức tuần trước; null nếu tuần trước chưa có ngân sách"
    )
    last_week_overspent: int
