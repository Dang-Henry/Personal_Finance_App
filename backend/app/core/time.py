"""Giờ Việt Nam dùng chung cho mọi nghiệp vụ theo ngày/tuần.

transaction_date là ngày lịch giờ VN, nên "hôm nay", tuần T2–CN và hạn mức AI theo ngày đều
tính theo Asia/Ho_Chi_Minh, không theo users.timezone.
"""

from datetime import date, datetime
from zoneinfo import ZoneInfo

VN_TZ = ZoneInfo("Asia/Ho_Chi_Minh")


def today_vn() -> date:
    return datetime.now(VN_TZ).date()


def vn_date(moment: datetime) -> date:
    """Ngày lịch giờ VN của một mốc thời gian có múi giờ (vd giá trị timestamptz từ DB)."""
    return moment.astimezone(VN_TZ).date()
