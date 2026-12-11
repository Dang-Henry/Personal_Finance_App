"""Chạy 30 case chuẩn trong parser_test_cases.json qua toàn bộ pipeline Regex."""

import json
from pathlib import Path

import pytest

from app.services.parser.pipeline import CONFIDENCE_THRESHOLD, parse

CASES = json.loads(Path(__file__).with_name("parser_test_cases.json").read_text(encoding="utf-8"))[
    "test_cases"
]
REGEX_CASES = [c for c in CASES if not c["expected"]["requires_ai_fallback"]]
FALLBACK_CASES = [c for c in CASES if c["expected"]["requires_ai_fallback"]]


def test_case_file_has_expected_split():
    assert (len(REGEX_CASES), len(FALLBACK_CASES)) == (25, 5)


@pytest.mark.parametrize("case", REGEX_CASES, ids=[c["id"] for c in REGEX_CASES])
def test_regex_handles_case(case):
    result = parse(case["raw_input"], input_method=case["input_method"])
    expected = case["expected"]["transactions"]

    got = [(t.amount, t.category_code, t.date_offset_days) for t in result.transactions]
    want = [(e["amount"], e["category_id"], e["date_offset_days"]) for e in expected]
    assert got == want
    assert all(isinstance(t.amount, int) for t in result.transactions)
    assert all(t.confidence_score >= CONFIDENCE_THRESHOLD for t in result.transactions)
    assert result.requires_ai_fallback is False


@pytest.mark.parametrize("case", FALLBACK_CASES, ids=[c["id"] for c in FALLBACK_CASES])
def test_complex_case_routes_to_ai(case):
    result = parse(case["raw_input"], input_method=case["input_method"])
    assert result.requires_ai_fallback is True
    assert result.confidence_score < CONFIDENCE_THRESHOLD
    assert result.signals, "phải nêu được tín hiệu phức tạp đã phát hiện"
