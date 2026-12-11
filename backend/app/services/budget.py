"""Quỹ "Tiêu không áy náy".

- weekly_guilt_free = (monthly_income − fixed_expenses − savings_goal) // 4. Kế hoạch vượt thu
  nhập thì về 0 và bật cờ plan_exceeds_income.
- Tuần = Thứ 2 – Chủ nhật theo giờ Asia/Ho_Chi_Minh (luôn giờ VN, không theo users.timezone,
  vì transaction_date là ngày lịch giờ VN).
- Chỉ tính chi ở danh mục không cố định (giao dịch chưa phân loại cũng tính).
- Cộng dồn chỉ bắt đầu từ tuần đầu tiên được cấu hình TRỌN VẸN sau settings_updated_at (ngày
  lưu cài đặt, giờ VN, phải <= Thứ 2 của tuần đó). Mỗi tuần: available = weekly + prev_carry,
  carry = max(0, available − spent). Tính tối đa MAX_CARRY_WEEKS tuần gần nhất. Tuần lố không
  trừ sang tuần sau, chỉ báo last_week_overspent so với last_week_available.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from app.models import User
from app.repositories import transaction_repository

VN_TZ = ZoneInfo("Asia/Ho_Chi_Minh")
WEEKS_PER_MONTH = 4
MAX_CARRY_WEEKS = 4
WEEK = timedelta(days=7)


@dataclass(frozen=True)
class BudgetSummary:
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
    # None = tuần trước chưa có ngân sách (chưa cài đặt, hoặc mới cài từ tuần này).
    last_week_available: int | None
    last_week_overspent: int


def today_vn() -> date:
    return datetime.now(VN_TZ).date()


def weekly_guilt_free(
    monthly_income: int, fixed_expenses: int, savings_goal: int
) -> tuple[int, bool]:
    """(ngân sách tuần, kế hoạch có vượt thu nhập không)."""
    raw = (monthly_income - fixed_expenses - savings_goal) // WEEKS_PER_MONTH
    return max(0, raw), raw < 0


def week_start(day: date) -> date:
    return day - timedelta(days=day.weekday())


def first_full_week(settings_since: date) -> date:
    """Thứ 2 đầu tiên mà cả tuần đã có cài đặt (chính ngày đó nếu lưu vào Thứ 2)."""
    monday = week_start(settings_since)
    return monday if monday == settings_since else monday + WEEK


def compute_summary(
    *,
    weekly: int,
    plan_exceeds_income: bool,
    today: date,
    settings_since: date | None,
    spent_by_week: Mapping[date, int],
) -> BudgetSummary:
    this_week = week_start(today)
    last_week = this_week - WEEK

    last_week_spent = spent_by_week.get(last_week, 0)
    carry = 0
    last_week_available: int | None = None
    if settings_since is not None:
        week = max(first_full_week(settings_since), this_week - MAX_CARRY_WEEKS * WEEK)
        while week < this_week:
            available = weekly + carry
            if week == last_week:
                last_week_available = available
            carry = max(0, available - spent_by_week.get(week, 0))
            week += WEEK
        if last_week_available is None and settings_since < this_week:
            # Cài đặt giữa tuần trước: không cộng dồn, nhưng tuần đó đã có ngân sách để so.
            last_week_available = weekly
    last_week_overspent = (
        0 if last_week_available is None else max(0, last_week_spent - last_week_available)
    )

    available = weekly + carry
    spent = spent_by_week.get(this_week, 0)
    remaining = available - spent
    return BudgetSummary(
        week_start=this_week,
        week_end=this_week + timedelta(days=6),
        weekly_guilt_free=weekly,
        plan_exceeds_income=plan_exceeds_income,
        carry_over=carry,
        available=available,
        spent=spent,
        remaining=remaining,
        is_over_budget=remaining < 0,
        last_week_spent=last_week_spent,
        last_week_available=last_week_available,
        last_week_overspent=last_week_overspent,
    )


def get_summary(db: Session, user: User, today: date | None = None) -> BudgetSummary:
    today = today or today_vn()
    this_week = week_start(today)
    weekly, exceeds = weekly_guilt_free(user.monthly_income, user.fixed_expenses, user.savings_goal)
    settings_since = (
        user.settings_updated_at.astimezone(VN_TZ).date() if user.settings_updated_at else None
    )
    spent_by_week = transaction_repository.sum_non_fixed_by_week(
        db, user.id, this_week - MAX_CARRY_WEEKS * WEEK, this_week + WEEK
    )
    return compute_summary(
        weekly=weekly,
        plan_exceeds_income=exceeds,
        today=today,
        settings_since=settings_since,
        spent_by_week=spent_by_week,
    )
