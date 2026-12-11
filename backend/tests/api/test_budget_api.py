"""PUT /users/settings và GET /budget/summary trên Postgres thật.

Ngày giao dịch lấy từ `week_start` trong chính response /budget/summary, nên test không bị
lệch khi chạy qua 00:00 giờ VN.
"""

import uuid
from datetime import UTC, date, datetime, timedelta

import pytest
from sqlalchemy import select

from app.models import User

SETTINGS = {"monthly_income": 20_000_000, "fixed_expenses": 6_000_000, "savings_goal": 6_000_000}
WEEKLY = (20_000_000 - 6_000_000 - 6_000_000) // 4  # 2.000.000


@pytest.fixture
def headers():
    return {"X-Device-ID": str(uuid.uuid4())}


def summary(client, headers):
    resp = client.get("/budget/summary", headers=headers)
    assert resp.status_code == 200, resp.text
    return resp.json()


def confirm(client, headers, categories, day, *pairs):
    items = [
        {
            "amount": amount,
            "category_id": categories[code],
            "transaction_date": day.isoformat(),
            "parsed_by": "regex",
        }
        for amount, code in pairs
    ]
    resp = client.post(
        "/transactions/confirm",
        json={
            "raw_input": "cà phê 35k, đổ xăng 80k",
            "input_method": "text",
            "transactions": items,
        },
        headers=headers,
    )
    assert resp.status_code == 201, resp.text


def mid_week(body) -> date:
    """Thứ 4 của tuần mà summary đang báo: chắc chắn nằm trong tuần đó."""
    return date.fromisoformat(body["week_start"]) + timedelta(days=2)


def user_of(db, headers) -> User:
    return db.scalar(select(User).where(User.device_id == headers["X-Device-ID"]))


# --- PUT /users/settings ------------------------------------------------------------------


def test_put_settings_updates_user_and_stamps_time(client, headers, db_session):
    before = datetime.now(UTC)
    resp = client.put("/users/settings", json=SETTINGS, headers=headers)
    assert resp.status_code == 200
    body = resp.json()
    assert {k: body[k] for k in SETTINGS} == SETTINGS

    stamp = user_of(db_session, headers).settings_updated_at
    assert stamp is not None and stamp >= before


@pytest.mark.parametrize(
    "patch",
    [
        {"monthly_income": -1},
        {"savings_goal": 1.5},
        {"fixed_expenses": "100k"},
        {"monthly_income": 10**12 + 1},
    ],
)
def test_put_settings_rejects_invalid_values(client, headers, patch):
    assert client.put("/users/settings", json=SETTINGS | patch, headers=headers).status_code == 422


def test_put_settings_requires_all_fields(client, headers):
    partial = {"monthly_income": 1_000_000}
    assert client.put("/users/settings", json=partial, headers=headers).status_code == 422


# --- GET /budget/summary ------------------------------------------------------------------


def test_summary_reflects_confirm_immediately(client, headers, categories):
    client.put("/users/settings", json=SETTINGS, headers=headers)
    before = summary(client, headers)
    assert before["weekly_guilt_free"] == WEEKLY
    assert before["spent"] == 0

    confirm(
        client,
        headers,
        categories,
        mid_week(before),
        (35_000, "ca_phe_giai_tri"),
        (80_000, "di_chuyen"),
    )
    after = summary(client, headers)

    if after["week_start"] == before["week_start"]:
        assert after["spent"] == 115_000
        assert after["remaining"] == before["remaining"] - 115_000
    else:  # hai request rơi vào hai tuần (chạy qua 00:00 đêm Chủ nhật giờ VN)
        assert after["last_week_spent"] == 115_000


def test_fixed_category_spend_does_not_reduce_fund(client, headers, categories):
    client.put("/users/settings", json=SETTINGS, headers=headers)
    day = mid_week(summary(client, headers))
    confirm(client, headers, categories, day, (5_000_000, "nha_cua_hoa_don"))
    assert summary(client, headers)["spent"] == 0


def test_summary_flags_plan_exceeding_income(client, headers):
    over = {"monthly_income": 10_000_000, "fixed_expenses": 7_000_000, "savings_goal": 5_000_000}
    client.put("/users/settings", json=over, headers=headers)
    body = summary(client, headers)
    assert body["weekly_guilt_free"] == 0
    assert body["plan_exceeds_income"] is True


def test_summary_week_is_monday_to_sunday(client, headers):
    body = summary(client, headers)
    start = date.fromisoformat(body["week_start"])
    end = date.fromisoformat(body["week_end"])
    assert start.weekday() == 0 and (end - start).days == 6


# 🔴 Finding 1 qua API: user được tạo từ lâu (vd app gọi /users/me), tuần này mới cài settings.
def test_old_user_setting_budget_this_week_gets_no_carry(client, headers, db_session):
    client.get("/users/me", headers=headers)
    user = user_of(db_session, headers)
    user.created_at = datetime(2025, 1, 1, tzinfo=UTC)
    db_session.commit()

    client.put("/users/settings", json=SETTINGS, headers=headers)
    body = summary(client, headers)

    assert body["carry_over"] == 0
    assert body["available"] == WEEKLY


LONG_AGO = datetime(2025, 1, 1, tzinfo=UTC)


def configured_long_ago(client, headers, db_session) -> User:
    client.put("/users/settings", json=SETTINGS, headers=headers)
    user = user_of(db_session, headers)
    user.settings_updated_at = LONG_AGO
    db_session.commit()
    return user


def test_changing_settings_resets_carry(client, headers, db_session):
    configured_long_ago(client, headers, db_session)
    assert summary(client, headers)["carry_over"] > 0  # không chi gì -> có dư

    changed = SETTINGS | {"savings_goal": SETTINGS["savings_goal"] + 1_000_000}
    client.put("/users/settings", json=changed, headers=headers)
    assert summary(client, headers)["carry_over"] == 0


# Review lần 2, finding 4: app gửi lại cài đặt y hệt (vd mỗi lần mở app) không được xoá quỹ.
def test_resaving_identical_settings_keeps_timestamp_and_carry(client, headers, db_session):
    user = configured_long_ago(client, headers, db_session)
    carry_before = summary(client, headers)["carry_over"]

    client.put("/users/settings", json=SETTINGS, headers=headers)

    db_session.refresh(user)
    assert user.settings_updated_at == LONG_AGO
    assert summary(client, headers)["carry_over"] == carry_before > 0


def test_first_save_stamps_even_when_values_equal_defaults(client, headers, db_session):
    zeros = {"monthly_income": 0, "fixed_expenses": 0, "savings_goal": 0}
    client.put("/users/settings", json=zeros, headers=headers)
    assert user_of(db_session, headers).settings_updated_at is not None


def test_summary_reports_null_last_week_available_before_any_settings(client, headers):
    body = summary(client, headers)
    assert body["last_week_available"] is None
    assert body["last_week_overspent"] == 0
