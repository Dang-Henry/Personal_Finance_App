"""Gemini Flash fallback: chỉ gọi khi parser Regex trả route "ai_fallback".

- System prompt cố định (SYSTEM_PROMPT); user prompt chỉ là `raw_input` để tiết kiệm token.
- Structured output: `response_schema=list[AiTransaction]`, `category_id` là Literal nên Gemini
  chỉ được trả các mã có trong dictionaries.json (test giữ hai danh sách khớp nhau).
- Vẫn hậu kiểm output: mã lạ -> "khac", số tiền <= 0 bị bỏ, ngày kẹp trong [-31, 0].
"""

import logging
from typing import Literal, Protocol

from google import genai
from google.genai import types
from pydantic import BaseModel

from app.services.parser.categorizer import FALLBACK_CODE
from app.services.parser.lexicon import load_lexicon
from app.services.parser.pipeline import ParsedTransaction

logger = logging.getLogger(__name__)

AI_CONFIDENCE = 0.9
MIN_DATE_OFFSET = -31
# Gemini từ chối deadline < 10s ("Minimum allowed deadline is 10s").
MIN_TIMEOUT_MS = 10_000

CategoryId = Literal[
    "an_uong",
    "ca_phe_giai_tri",
    "tap_hoa_sieu_thi",
    "di_chuyen",
    "nha_cua_hoa_don",
    "mua_sam",
    "suc_khoe",
    "giao_duc_phat_trien",
    "hieu_hi_qua_tang",
    "khac",
]

SYSTEM_PROMPT = """Extract Vietnamese personal expenses into JSON. Calculate the user's ACTUAL net spend only.

Rules:
- Math: Apply splits ("chia 4" -> /4), quantities ("3 ly mỗi ly 45k" -> 135000), discounts ("giảm 50k" -> -50000), and exclude reimbursed shares ("trả hộ đã ck lại").
- Currency (VND int): k/cành/nghìn=1000, lít/xị=100000, củ/chai/tr=1000000, rưỡi=+0.5 unit, nửa củ=500000. Ignore volume units (e.g., "2 lít xăng").
- date_offset_days: 0 (today/unspecified), -1 (hôm qua/tối qua), -2 (hôm kia).
- category_id MUST be one of: an_uong, ca_phe_giai_tri, tap_hoa_sieu_thi, di_chuyen, nha_cua_hoa_don, mua_sam, suc_khoe, giao_duc_phat_trien, hieu_hi_qua_tang, khac.
- note: concise Vietnamese (2–6 words)."""


class AiTransaction(BaseModel):
    amount: int
    category_id: CategoryId
    note: str
    date_offset_days: int


class AiUnavailableError(Exception):
    """Gemini lỗi, timeout, hoặc trả output không đọc được."""


class FallbackParser(Protocol):
    def parse(self, raw_input: str, input_method: str) -> list[ParsedTransaction]: ...


class GeminiFallbackParser:
    def __init__(self, client: genai.Client, model: str, timeout_ms: int | None = None) -> None:
        self.client = client
        self.model = model
        self.timeout_ms = timeout_ms

    @classmethod
    def from_settings(
        cls, *, api_key: str, model: str, timeout_ms: int
    ) -> "GeminiFallbackParser | None":
        if not api_key:
            return None
        if timeout_ms < MIN_TIMEOUT_MS:
            logger.warning(
                "GEMINI_TIMEOUT_MS=%d is below Gemini's minimum deadline; using %d ms",
                timeout_ms,
                MIN_TIMEOUT_MS,
            )
            timeout_ms = MIN_TIMEOUT_MS
        client = genai.Client(api_key=api_key, http_options=types.HttpOptions(timeout=timeout_ms))
        return cls(client=client, model=model, timeout_ms=timeout_ms)

    def parse(self, raw_input: str, input_method: str) -> list[ParsedTransaction]:
        try:
            response = self.client.models.generate_content(
                model=self.model,
                contents=raw_input,
                config=types.GenerateContentConfig(
                    system_instruction=SYSTEM_PROMPT,
                    response_mime_type="application/json",
                    response_schema=list[AiTransaction],
                    temperature=0.0,
                ),
            )
        except Exception as exc:  # SDK ném nhiều loại lỗi mạng/HTTP khác nhau
            raise AiUnavailableError(str(exc)) from exc

        result = response.parsed
        if not isinstance(result, list) or not all(isinstance(t, AiTransaction) for t in result):
            raise AiUnavailableError("Gemini trả về output không đúng schema")
        return [_clean(tx) for tx in result if tx.amount > 0]


def _clean(tx: AiTransaction) -> ParsedTransaction:
    known = {c.code for c in load_lexicon().categories}
    return ParsedTransaction(
        amount=tx.amount,
        category_code=tx.category_id if tx.category_id in known else FALLBACK_CODE,
        note=tx.note.strip(),
        date_offset_days=min(0, max(MIN_DATE_OFFSET, tx.date_offset_days)),
        confidence_score=AI_CONFIDENCE,
        parsed_by="ai_fallback",
    )
