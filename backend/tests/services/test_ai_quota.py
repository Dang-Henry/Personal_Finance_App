"""Hạn mức gọi Gemini theo user/ngày VN, trên Postgres thật."""

import uuid
from datetime import date

from app.models import User
from app.repositories import ai_usage_repository


def make_user(db) -> User:
    user = User(device_id=str(uuid.uuid4()))
    db.add(user)
    db.flush()
    return user


DAY = date(2026, 12, 10)


def test_reserve_allows_exactly_limit_calls_per_day(db_session):
    user = make_user(db_session)
    results = [ai_usage_repository.try_reserve(db_session, user.id, DAY, limit=3) for _ in range(5)]
    assert results == [True, True, True, False, False]


def test_quota_resets_on_next_vietnam_day(db_session):
    user = make_user(db_session)
    for _ in range(3):
        ai_usage_repository.try_reserve(db_session, user.id, DAY, limit=3)
    assert ai_usage_repository.try_reserve(db_session, user.id, DAY, limit=3) is False
    assert ai_usage_repository.try_reserve(db_session, user.id, date(2026, 12, 11), limit=3) is True


def test_quota_is_per_user(db_session):
    a, b = make_user(db_session), make_user(db_session)
    for _ in range(2):
        ai_usage_repository.try_reserve(db_session, a.id, DAY, limit=2)
    assert ai_usage_repository.try_reserve(db_session, a.id, DAY, limit=2) is False
    assert ai_usage_repository.try_reserve(db_session, b.id, DAY, limit=2) is True


def test_used_today_counts_reservations(db_session):
    user = make_user(db_session)
    assert ai_usage_repository.used_on(db_session, user.id, DAY) == 0
    ai_usage_repository.try_reserve(db_session, user.id, DAY, limit=10)
    ai_usage_repository.try_reserve(db_session, user.id, DAY, limit=10)
    assert ai_usage_repository.used_on(db_session, user.id, DAY) == 2


def test_zero_or_negative_limit_never_reserves(db_session):
    # Đặt AI_DAILY_LIMIT_PER_USER=0 (tắt AI) thì không được gọi Gemini lần nào.
    user = make_user(db_session)
    for limit in (0, -1):
        assert ai_usage_repository.try_reserve(db_session, user.id, DAY, limit=limit) is False
    assert ai_usage_repository.used_on(db_session, user.id, DAY) == 0
