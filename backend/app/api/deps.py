"""Auth dependency dùng chung cho mọi router nghiệp vụ.

Router chỉ biết `User` (khoá `users.id`), không biết user đăng nhập bằng cách nào. Khi nâng
cấp lên Google/Apple, chỉ cần sửa file này (đọc Bearer token thay cho X-Device-ID); các API
nghiệp vụ giữ nguyên.
"""

import re
from functools import lru_cache
from typing import Annotated

from fastapi import Depends, Header, HTTPException, status
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.db import get_db
from app.models import User
from app.repositories import user_repository
from app.services.ai.fallback_parser import FallbackParser, GeminiFallbackParser

# UUID do app sinh; cho phép chữ, số, gạch ngang để khỏi bó cứng định dạng.
_DEVICE_ID_RE = re.compile(r"^[A-Za-z0-9-]{8,64}$")

DeviceIdHeader = Annotated[str | None, Header()]
DbSession = Annotated[Session, Depends(get_db)]


def parse_device_id(raw: str | None) -> str:
    """Trả về device_id hợp lệ, hoặc raise 401 (thiếu header) / 400 (sai định dạng)."""
    if not raw:
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED,
            "Thiếu header X-Device-ID",
            headers={"WWW-Authenticate": "Device"},
        )
    device_id = raw.strip()
    if not _DEVICE_ID_RE.fullmatch(device_id):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "X-Device-ID không hợp lệ")
    return device_id


def get_current_user(db: DbSession, x_device_id: DeviceIdHeader = None) -> User:
    """Mặc định cho mọi endpoint nghiệp vụ: chưa có user thì tự tạo user ẩn danh."""
    device_id = parse_device_id(x_device_id)
    user = user_repository.get_by_device_id(db, device_id)
    if user is None:
        user = user_repository.create_anonymous(db, device_id)
    return user


def get_existing_user(db: DbSession, x_device_id: DeviceIdHeader = None) -> User:
    """Cho endpoint không được phép tạo user mới: chưa có user thì 401."""
    device_id = parse_device_id(x_device_id)
    user = user_repository.get_by_device_id(db, device_id)
    if user is None:
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED,
            "Thiết bị chưa đăng ký",
            headers={"WWW-Authenticate": "Device"},
        )
    return user


# Router nghiệp vụ dùng: `def handler(user: CurrentUser): ...`
CurrentUser = Annotated[User, Depends(get_current_user)]
ExistingUser = Annotated[User, Depends(get_existing_user)]


@lru_cache(maxsize=1)
def get_fallback_parser() -> FallbackParser | None:
    """Gemini fallback dùng chung; None khi chưa có GEMINI_API_KEY."""
    return GeminiFallbackParser.from_settings(
        api_key=settings.gemini_api_key.get_secret_value(),
        model=settings.gemini_model,
        timeout_ms=settings.gemini_timeout_ms,
    )
