"""Test lớp Gemini fallback.

Unit test dùng `_FakeGenAIClient` thay cho SDK google-genai: chỉ kiểm phần code của mình
(prompt, cấu hình structured output, hậu kiểm/làm sạch output, xử lý lỗi). Kết quả AI thật
được kiểm ở `test_real_gemini_*`, tự bỏ qua khi chưa có GEMINI_API_KEY.
"""

import re
from types import SimpleNamespace
from typing import get_args

import pytest

from app.core.config import settings
from app.services.ai.fallback_parser import (
    AI_CONFIDENCE,
    SYSTEM_PROMPT,
    AiTransaction,
    AiUnavailableError,
    GeminiFallbackParser,
)
from app.services.parser.lexicon import load_lexicon


class _FakeModels:
    def __init__(self, parsed=None, error=None):
        self.parsed, self.error, self.calls = parsed, error, []

    def generate_content(self, *, model, contents, config):
        self.calls.append(SimpleNamespace(model=model, contents=contents, config=config))
        if self.error:
            raise self.error
        return SimpleNamespace(parsed=self.parsed)


class _FakeGenAIClient:
    def __init__(self, **kwargs):
        self.models = _FakeModels(**kwargs)


def make_parser(**kwargs) -> tuple[GeminiFallbackParser, _FakeModels]:
    client = _FakeGenAIClient(**kwargs)
    return GeminiFallbackParser(client=client, model="test-model"), client.models


def ai_result(*txs: AiTransaction) -> list[AiTransaction]:
    return list(txs)


def dictionary_codes() -> list[str]:
    return [c.code for c in load_lexicon().categories]


def test_maps_ai_output_to_parsed_transactions():
    parser, _ = make_parser(
        parsed=ai_result(
            AiTransaction(amount=200_000, category_id="an_uong", note="lẩu", date_offset_days=-1)
        )
    )
    [tx] = parser.parse("hôm qua ăn lẩu 4 người 800k chia đều", "voice")
    assert (tx.amount, tx.category_code, tx.date_offset_days) == (200_000, "an_uong", -1)
    assert tx.parsed_by == "ai_fallback"
    assert tx.confidence_score == AI_CONFIDENCE


def test_unknown_category_code_becomes_khac():
    parser, _ = make_parser(
        parsed=ai_result(
            AiTransaction.model_construct(
                amount=50_000, category_id="crypto", note="x", date_offset_days=0
            )
        )
    )
    assert parser.parse("abc 50k", "text")[0].category_code == "khac"


def test_drops_non_positive_amounts_and_clamps_dates():
    parser, _ = make_parser(
        parsed=ai_result(
            AiTransaction(amount=0, category_id="an_uong", note="free", date_offset_days=0),
            AiTransaction(amount=-5_000, category_id="an_uong", note="neg", date_offset_days=0),
            AiTransaction(amount=30_000, category_id="an_uong", note="future", date_offset_days=3),
            AiTransaction(amount=40_000, category_id="an_uong", note="old", date_offset_days=-400),
        )
    )
    txs = parser.parse("...", "voice")
    assert [(t.amount, t.date_offset_days) for t in txs] == [(30_000, 0), (40_000, -31)]


def test_request_uses_structured_output_system_prompt_and_raw_input_only():
    parser, models = make_parser(parsed=ai_result())
    parser.parse("mua 3 ly cà phê mỗi ly 45k", "voice")
    [call] = models.calls
    assert call.model == "test-model"
    assert call.contents == "mua 3 ly cà phê mỗi ly 45k"  # không thêm câu dẫn
    assert call.config.system_instruction == SYSTEM_PROMPT
    assert call.config.response_schema == list[AiTransaction]
    assert call.config.response_mime_type == "application/json"
    assert call.config.temperature == 0.0


def test_system_prompt_is_the_agreed_text():
    assert SYSTEM_PROMPT.startswith(
        "Extract Vietnamese personal expenses into JSON. Calculate the user's ACTUAL net spend only."
    )
    assert "- note: concise Vietnamese (2–6 words)." in SYSTEM_PROMPT


def test_schema_category_literal_matches_dictionary():
    allowed = list(get_args(AiTransaction.model_fields["category_id"].annotation))
    assert allowed == dictionary_codes()


def test_system_prompt_category_list_matches_dictionary():
    line = re.search(r"category_id MUST be one of: (.+)\.", SYSTEM_PROMPT).group(1)
    assert [c.strip() for c in line.split(",")] == dictionary_codes()


def test_api_error_raises_ai_unavailable():
    parser, _ = make_parser(error=RuntimeError("503 overloaded"))
    with pytest.raises(AiUnavailableError):
        parser.parse("x", "text")


def test_unparseable_response_raises_ai_unavailable():
    parser, _ = make_parser(parsed=None)
    with pytest.raises(AiUnavailableError):
        parser.parse("x", "text")


def test_from_settings_without_key_returns_none():
    assert GeminiFallbackParser.from_settings(api_key="", model="m", timeout_ms=1000) is None


# --- Gọi Gemini thật (DoD Ngày 3) -----------------------------------------------------------

requires_key = pytest.mark.skipif(
    not settings.gemini_api_key.get_secret_value(),
    reason="cần GEMINI_API_KEY (env hoặc backend/.env) để gọi Gemini thật",
)


@requires_key
def test_real_gemini_splits_the_bill():
    parser = GeminiFallbackParser.from_settings(
        api_key=settings.gemini_api_key.get_secret_value(),
        model=settings.gemini_model,
        timeout_ms=20_000,
    )
    txs = parser.parse("ăn lẩu 4 người hết 800k chia đều", "voice")
    assert [(t.amount, t.category_code) for t in txs] == [(200_000, "an_uong")]


def test_timeout_below_gemini_minimum_is_raised_to_minimum():
    # Gemini trả 400 "Minimum allowed deadline is 10s" nếu timeout < 10s.
    parser = GeminiFallbackParser.from_settings(api_key="k", model="m", timeout_ms=8_000)
    assert parser.timeout_ms == 10_000


def test_default_timeout_is_accepted_by_gemini():
    from app.core.config import Settings

    assert Settings.model_fields["gemini_timeout_ms"].default >= 10_000


def test_api_key_never_appears_in_settings_repr():
    from app.core.config import Settings

    s = Settings(gemini_api_key="super-secret-key-123")
    assert "super-secret-key-123" not in repr(s)
    assert "super-secret-key-123" not in str(s.model_dump())


def test_timeout_clamp_logs_a_warning(caplog):
    with caplog.at_level("WARNING"):
        GeminiFallbackParser.from_settings(api_key="k", model="m", timeout_ms=3_000)
    assert "GEMINI_TIMEOUT_MS" in caplog.text


def test_timeout_at_or_above_minimum_does_not_warn(caplog):
    with caplog.at_level("WARNING"):
        GeminiFallbackParser.from_settings(api_key="k", model="m", timeout_ms=10_000)
    assert caplog.text == ""
