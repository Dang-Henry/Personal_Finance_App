"""Chuẩn hoá vị trí dấu thanh: kiểu cũ (hoá, khoẻ, thuỷ) và kiểu mới (hóa, khỏe, thủy)
phải ra cùng một chuỗi, để từ khoá trong từ điển khớp với text từ STT/OCR."""

import pytest

from app.services.parser.categorizer import categorize
from app.services.parser.lexicon import normalize


@pytest.mark.parametrize(
    "old_style, new_style",
    [
        ("hoá", "hóa"),
        ("khoá", "khóa"),
        ("khoẻ", "khỏe"),
        ("thuỷ", "thủy"),
        ("hoà", "hòa"),
        ("loã", "lõa"),
        ("tuý", "túy"),
    ],
)
def test_old_and_new_tone_placement_normalize_the_same(old_style, new_style):
    assert normalize(old_style) == normalize(new_style)


@pytest.mark.parametrize(
    "word",
    [
        "tiền",
        "được",
        "người",
        "ngoài",
        "quả",
        "giá",
        "gì",
        "khuyến",
        "mưa",
        "của",
        "chuối",
        "muốn",
        "hoàng",
        "xoáy",
        "yêu",
        "nhậu",
        "phở",
        "củ",
        "rưỡi",
        "thuốc",
    ],
)
def test_standard_words_are_unchanged(word):
    assert normalize(word) == word


@pytest.mark.parametrize("word", ["highlands", "fpt", "winmart+", "50k", "7-eleven"])
def test_words_without_tone_are_unchanged(word):
    assert normalize(word) == word


def test_normalize_keeps_length_so_amount_positions_stay_valid():
    text = "Bách Hoá Xanh 50k, khoẻ"
    assert len(normalize(text)) == len(text)


@pytest.mark.parametrize(
    "text, code",
    [
        ("đi bách hoá xanh", "tap_hoa_sieu_thi"),
        ("đóng tiền khoá học", "giao_duc_phat_trien"),
        ("tạp hoá đầu ngõ", "tap_hoa_sieu_thi"),
    ],
)
def test_old_style_input_matches_dictionary_keywords(text, code):
    assert categorize(text).code == code
