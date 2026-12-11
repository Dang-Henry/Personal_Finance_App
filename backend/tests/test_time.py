from datetime import UTC, date, datetime

from app.core.time import VN_TZ, today_vn, vn_date


def test_vn_tz_is_ho_chi_minh():
    assert str(VN_TZ) == "Asia/Ho_Chi_Minh"


def test_today_vn_matches_vietnam_calendar():
    before = datetime.now(VN_TZ).date()
    got = today_vn()
    after = datetime.now(VN_TZ).date()
    assert got in {before, after}


def test_vn_date_crosses_midnight_at_17h_utc():
    # 17:00 UTC = 00:00 hôm sau ở VN (UTC+7).
    assert vn_date(datetime(2026, 12, 13, 16, 59, tzinfo=UTC)) == date(2026, 12, 13)
    assert vn_date(datetime(2026, 12, 13, 17, 0, tzinfo=UTC)) == date(2026, 12, 14)
