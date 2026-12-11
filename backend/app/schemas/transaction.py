import uuid
from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

# Trần 1.000 tỷ VND: đủ cho chi tiêu cá nhân, và luôn nằm trong BIGINT (~9,2e18).
MAX_AMOUNT = 10**12

InputMethod = Literal["voice", "ocr", "text"]
ParsedBy = Literal["regex", "ai_fallback"]
RawInput = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]


class ParseRequest(BaseModel):
    raw_input: RawInput
    input_method: InputMethod


class ProposedTransactionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    amount: int | None
    category_code: str
    category_id: int | None
    note: str
    transaction_date: date
    date_offset_days: int
    confidence_score: float
    parsed_by: ParsedBy


class ParseResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    transactions: list[ProposedTransactionOut]
    route: Literal["ok", "ask_user", "ai_fallback"]
    signals: list[str]
    ai_error: str | None


class ConfirmItemIn(BaseModel):
    id: uuid.UUID | None = Field(default=None, description="UUID do app sinh để gửi lại an toàn")
    amount: int = Field(gt=0, le=MAX_AMOUNT, strict=True)
    category_id: int
    note: str | None = Field(default=None, max_length=500)
    transaction_date: date
    parsed_by: ParsedBy
    confidence_score: float | None = Field(default=None, ge=0, le=1)


class ConfirmRequest(BaseModel):
    raw_input: RawInput
    input_method: InputMethod
    transactions: list[ConfirmItemIn] = Field(min_length=1, max_length=20)

    @model_validator(mode="after")
    def _ids_unique_in_batch(self) -> "ConfirmRequest":
        ids = [t.id for t in self.transactions if t.id is not None]
        if len(ids) != len(set(ids)):
            raise ValueError("Một id giao dịch xuất hiện nhiều lần trong cùng request")
        return self


class TransactionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    amount: int
    category_id: int | None
    note: str | None
    raw_input: str | None
    input_method: InputMethod
    parsed_by: ParsedBy
    happiness_score: int | None
    confidence_score: float | None
    transaction_date: date
    created_at: datetime
