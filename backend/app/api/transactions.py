import uuid
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.api.deps import CurrentUser, DbSession, get_fallback_parser
from app.schemas.transaction import (
    ConfirmRequest,
    ParseRequest,
    ParseResponse,
    TransactionOut,
)
from app.services import transaction_service
from app.services.ai.fallback_parser import FallbackParser

router = APIRouter(prefix="/transactions", tags=["transactions"])

Fallback = Annotated[FallbackParser | None, Depends(get_fallback_parser)]


@router.post("/parse", response_model=ParseResponse)
def parse_transactions(
    body: ParseRequest, user: CurrentUser, db: DbSession, fallback: Fallback
) -> ParseResponse:
    """Bóc giao dịch từ text (Regex trước, Gemini khi cần). Chưa lưu DB."""
    outcome = transaction_service.parse_input(db, user, body.raw_input, body.input_method, fallback)
    return ParseResponse.model_validate(outcome)


@router.post("/confirm", response_model=list[TransactionOut], status_code=status.HTTP_201_CREATED)
def confirm_transactions(body: ConfirmRequest, user: CurrentUser, db: DbSession) -> list:
    """Lưu các giao dịch user đã duyệt/sửa, kèm raw_input và parsed_by."""
    items = [transaction_service.ConfirmItem(**i.model_dump()) for i in body.transactions]
    try:
        saved = transaction_service.confirm(db, user, body.raw_input, body.input_method, items)
    except transaction_service.InvalidCategoryError as exc:
        # Số 422 viết thẳng: tên hằng trong starlette.status đổi giữa các phiên bản.
        raise HTTPException(422, str(exc)) from exc
    except transaction_service.IdConflictError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc
    return [TransactionOut.model_validate(t) for t in saved]


@router.get("", response_model=list[TransactionOut])
def list_transactions(
    user: CurrentUser,
    db: DbSession,
    day: Annotated[date | None, Query(alias="date", description="Một ngày (giờ VN)")] = None,
    month: Annotated[
        str | None, Query(pattern=r"^\d{4}-(0[1-9]|1[0-2])$", description="YYYY-MM (giờ VN)")
    ] = None,
) -> list:
    """Giao dịch theo ngày hoặc tháng; mặc định tháng hiện tại theo giờ của user."""
    if day is not None and month is not None:
        raise HTTPException(422, "Chỉ truyền một trong hai tham số: date hoặc month")
    rows = transaction_service.list_transactions(db, user, day=day, month=month)
    return [TransactionOut.model_validate(t) for t in rows]


@router.delete("/{transaction_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_transaction(transaction_id: uuid.UUID, user: CurrentUser, db: DbSession) -> None:
    """Xoá giao dịch của chính user. 404 nếu không tồn tại hoặc thuộc user khác."""
    if not transaction_service.delete(db, user, transaction_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Không tìm thấy giao dịch")
