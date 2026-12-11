"""Quỹ "Tiêu không áy náy": công thức, ranh giới tuần (T2–CN giờ VN), cộng dồn, cảnh báo, kiểu int.

Phần tính toán thuần (compute_summary) được test trực tiếp; phần cộng chi tiêu chạy trên
Postgres thật.
"""

import uuid
from datetime import UTC, date, datetime, timedelta

import pytest

from app.core.time import today_vn
from app.models import Transaction, User
from app.services.budget import (
    MAX_CARRY_WEEKS,
    compute_summary,
    get_summary,
    week_start,
    weekly_guilt_free,
)

# --- Công thức ngân sách tuần ------------------------------------------------------------


def test_weekly_budget_uses_integer_division():
    assert weekly_guilt_free(10_000_000, 3_000_000, 2_000_000) == (1_250_000, False)
    assert weekly_guilt_free(1_000_003, 0, 0) == (250_000, False)


def test_weekly_budget_is_int():
    value, _ = weekly_guilt_free(9_999_999, 1, 1)
    assert type(value) is int


def test_plan_exceeding_income_gives_zero_and_flag():
    assert weekly_guilt_free(10_000_000, 7_000_000, 5_000_000) == (0, True)


def test_plan_exactly_equal_to_income_is_zero_without_flag():
    assert weekly_guilt_free(10_000_000, 6_000_000, 4_000_000) == (0, False)


# --- Ranh giới tuần Thứ 2 – Chủ nhật -----------------------------------------------------


@pytest.mark.parametrize(
    "day, monday",
    [
        (date(2026, 12, 7), date(2026, 12, 7)),  # Thứ 2
        (date(2026, 12, 13), date(2026, 12, 7)),  # Chủ nhật cùng tuần
        (date(2026, 12, 14), date(2026, 12, 14)),  # Thứ 2 tuần sau
        (date(2026, 1, 1), date(2025, 12, 29)),  # tuần vắt qua năm
        (date(2026, 3, 1), date(2026, 2, 23)),  # tuần vắt qua tháng
    ],
)
def test_week_starts_on_monday(day, monday):
    assert week_start(day) == monday


# --- compute_summary: số dư, cộng dồn, cảnh báo --------------------------------------------

TODAY = date(2026, 12, 10)  # Thứ 5
THIS_WEEK = date(2026, 12, 7)
LAST_WEEK = date(2026, 11, 30)
WEEK_BEFORE = date(2026, 11, 23)
LONG_AGO = date(2026, 1, 1)


def summary(*, settings_since=WEEK_BEFORE, spent=None, weekly=1_000_000, exceeds=False):
    """Mặc định: cấu hình từ Thứ 2 tuần kia, nên chỉ 2 tuần (kia, trước) vào phép cộng dồn."""
    return compute_summary(
        weekly=weekly,
        plan_exceeds_income=exceeds,
        today=TODAY,
        settings_since=settings_since,
        spent_by_week=spent or {},
    )


def test_positive_balance_and_leftover_carry():
    s = summary(spent={THIS_WEEK: 400_000, LAST_WEEK: 700_000, WEEK_BEFORE: 1_000_000})
    assert s.carry_over == 300_000
    assert s.available == 1_300_000
    assert s.remaining == 900_000
    assert s.is_over_budget is False


def test_negative_balance_sets_warning():
    s = summary(spent={THIS_WEEK: 1_250_000, LAST_WEEK: 1_000_000, WEEK_BEFORE: 1_000_000})
    assert s.carry_over == 0
    assert s.remaining == -250_000
    assert s.is_over_budget is True


def test_last_week_overspend_is_not_deducted_but_reported():
    s = summary(spent={LAST_WEEK: 1_200_000, WEEK_BEFORE: 1_000_000})
    assert s.carry_over == 0
    assert s.available == 1_000_000
    assert s.last_week_overspent == 200_000


def test_carry_chains_across_weeks():
    # Tuần kia dư 300k -> tuần trước có 1,3tr, chi 1tr -> tuần này cộng dồn 300k.
    s = summary(spent={WEEK_BEFORE: 700_000, LAST_WEEK: 1_000_000})
    assert s.last_week_available == 1_300_000
    assert s.carry_over == 300_000


def test_carry_is_capped_to_recent_weeks():
    # Không chi gì suốt 10 tuần: chỉ tối đa MAX_CARRY_WEEKS tuần gần nhất được cộng dồn.
    s = summary(settings_since=LONG_AGO, spent={})
    assert s.carry_over == MAX_CARRY_WEEKS * 1_000_000


# 🔴 Finding 3: tiêu trong hạn mức weekly + prev_carry thì không bị báo lố.
def test_spending_within_last_week_available_is_not_overspent():
    s = summary(spent={WEEK_BEFORE: 700_000, LAST_WEEK: 1_200_000})
    assert s.last_week_available == 1_300_000
    assert s.last_week_overspent == 0
    assert s.carry_over == 100_000


# 🔴 Finding 1: user tạo từ trước nhưng mới cài settings lần đầu tuần này.
def test_no_carry_when_settings_first_set_this_week():
    s = summary(settings_since=date(2026, 12, 7), spent={LAST_WEEK: 800_000})
    assert s.carry_over == 0
    assert s.available == 1_000_000
    # Tuần trước chưa có ngân sách: không có hạn mức để so, nên không báo lố.
    assert s.last_week_available is None
    assert s.last_week_overspent == 0


# 🔴 Finding 2: cài settings vào Thứ 7 tuần trước (tuần trước không trọn vẹn).
def test_no_carry_when_settings_set_mid_last_week():
    s = summary(settings_since=date(2026, 12, 5), spent={LAST_WEEK: 100_000})
    assert s.carry_over == 0
    assert s.last_week_overspent == 0


# Review lần 2, finding 1: cài giữa tuần trước rồi chi lố thì vẫn báo theo công thức.
def test_overspend_reported_when_settings_set_mid_last_week():
    s = summary(weekly=500_000, settings_since=date(2026, 12, 2), spent={LAST_WEEK: 800_000})
    assert s.last_week_available == 500_000
    assert s.last_week_overspent == 300_000
    assert s.carry_over == 0


def test_carry_when_settings_set_on_last_monday():
    s = summary(settings_since=LAST_WEEK, spent={LAST_WEEK: 400_000})
    assert s.carry_over == 600_000


def test_no_carry_without_settings():
    s = summary(settings_since=None, spent={LAST_WEEK: 800_000})
    assert s.carry_over == 0
    assert s.last_week_available is None
    assert s.last_week_overspent == 0


@pytest.mark.parametrize(
    "settings_since, spent",
    [
        (WEEK_BEFORE, {LAST_WEEK: 1_700_000, WEEK_BEFORE: 200_000}),
        (date(2026, 12, 3), {LAST_WEEK: 1_700_000}),
        (LONG_AGO, {LAST_WEEK: 50_000}),
    ],
)
def test_overspent_always_matches_formula_when_available_known(settings_since, spent):
    s = summary(settings_since=settings_since, spent=spent)
    assert s.last_week_overspent == max(0, s.last_week_spent - s.last_week_available)


def test_summary_reports_week_bounds():
    s = summary()
    assert (s.week_start, s.week_end) == (THIS_WEEK, date(2026, 12, 13))


def test_all_money_fields_are_int():
    s = summary(spent={THIS_WEEK: 333_333, LAST_WEEK: 111_111, WEEK_BEFORE: 999_999})
    for field in (
        "weekly_guilt_free",
        "carry_over",
        "available",
        "spent",
        "remaining",
        "last_week_spent",
        "last_week_available",
        "last_week_overspent",
    ):
        assert type(getattr(s, field)) is int, field


# --- Chạy trên DB thật ---------------------------------------------------------------------


def make_user(
    db,
    *,
    settings_on=LONG_AGO,
    income=10_000_000,
    fixed=2_000_000,
    savings=4_000_000,
    timezone="Asia/Ho_Chi_Minh",
):
    stamp = None
    if settings_on is not None:
        stamp = datetime(settings_on.year, settings_on.month, settings_on.day, tzinfo=UTC)
    user = User(
        device_id=str(uuid.uuid4()),
        monthly_income=income,
        fixed_expenses=fixed,
        savings_goal=savings,
        settings_updated_at=stamp,
        timezone=timezone,
        created_at=datetime(2025, 1, 1, tzinfo=UTC),
    )
    db.add(user)
    db.flush()
    return user


def spend(db, user, categories, amount, day, code="an_uong"):
    db.add(
        Transaction(
            user_id=user.id,
            amount=amount,
            category_id=categories[code] if code else None,
            input_method="text",
            parsed_by="regex",
            raw_input="test",
            transaction_date=day,
        )
    )
    db.flush()


def fill_full_weeks(db, user, categories, *mondays):
    """Chi đúng 1tr (bằng ngân sách) ở các tuần cho trước để không có phần dư."""
    for monday in mondays:
        spend(db, user, categories, 1_000_000, monday)


def test_db_summary_counts_only_non_fixed_spend_in_this_week(db_session, categories):
    user = make_user(db_session)  # (10tr − 2tr − 4tr) // 4 = 1tr/tuần
    spend(db_session, user, categories, 100_000, date(2026, 12, 7))  # Thứ 2: tính
    spend(db_session, user, categories, 50_000, date(2026, 12, 13))  # Chủ nhật: tính
    spend(db_session, user, categories, 30_000, date(2026, 12, 10), code=None)  # chưa phân loại
    spend(db_session, user, categories, 3_000_000, date(2026, 12, 8), code="nha_cua_hoa_don")
    spend(db_session, user, categories, 70_000, date(2026, 12, 14))  # tuần sau: bỏ

    s = get_summary(db_session, user, today=TODAY)
    assert s.weekly_guilt_free == 1_000_000
    assert s.spent == 180_000


def test_db_summary_carries_last_week_leftover(db_session, categories):
    user = make_user(db_session)
    fill_full_weeks(
        db_session, user, categories, *(LAST_WEEK - timedelta(weeks=i) for i in range(1, 5))
    )
    spend(db_session, user, categories, 600_000, date(2026, 11, 30))  # Thứ 2 tuần trước
    spend(db_session, user, categories, 100_000, date(2026, 12, 6))  # Chủ nhật tuần trước

    s = get_summary(db_session, user, today=TODAY)
    assert s.last_week_spent == 700_000
    assert s.carry_over == 300_000
    assert s.remaining == 1_300_000


def test_db_summary_ignores_other_users(db_session, categories):
    user = make_user(db_session)
    other = make_user(db_session)
    spend(db_session, other, categories, 999_000, date(2026, 12, 8))
    assert get_summary(db_session, user, today=TODAY).spent == 0


def test_db_settings_first_set_this_week_gets_no_carry(db_session, categories):
    user = make_user(db_session, settings_on=date(2026, 12, 8))
    s = get_summary(db_session, user, today=TODAY)
    assert s.carry_over == 0
    assert s.available == 1_000_000


def test_db_settings_set_last_saturday_gets_no_carry(db_session, categories):
    user = make_user(db_session, settings_on=date(2026, 12, 5))
    assert get_summary(db_session, user, today=TODAY).carry_over == 0


# 🟣 Finding 4: tuần luôn tính theo giờ VN, không theo users.timezone.
def test_db_week_uses_vietnam_time_regardless_of_user_timezone(db_session, categories):
    user = make_user(db_session, timezone="America/Los_Angeles")
    before = today_vn()
    s = get_summary(db_session, user)
    after = today_vn()
    assert s.week_start in {week_start(before), week_start(after)}


def test_db_summary_values_are_int(db_session, categories):
    user = make_user(db_session)
    spend(db_session, user, categories, 123_456, date(2026, 12, 9))
    s = get_summary(db_session, user, today=TODAY)
    assert type(s.spent) is int and type(s.remaining) is int
