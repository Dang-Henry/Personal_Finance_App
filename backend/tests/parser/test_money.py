"""Unit test chuẩn hoá số tiền tiếng Việt (app/services/parser/money.py)."""

import pytest

from app.services.parser.money import normalize, parse_amounts


def amounts(text: str) -> list[int]:
    return [m.amount for m in parse_amounts(text)]


# --- Đơn vị tiếng lóng cơ bản ---------------------------------------------------------


@pytest.mark.parametrize(
    "text, expected",
    [
        ("ăn phở 50k", [50_000]),
        ("ăn phở 50 k", [50_000]),
        ("đổ xăng 80 cành", [80_000]),
        ("mua thuốc 120 nghìn", [120_000]),
        ("trà đá 5 ngàn", [5_000]),
        ("gửi xe 5 ngìn", [5_000]),
        ("tiền nhà 3tr", [3_000_000]),
        ("tiền nhà 3 triệu", [3_000_000]),
        ("mất 2 củ", [2_000_000]),
        ("điện thoại 5m", [5_000_000]),
        ("ăn nhậu 3 trăm", [300_000]),
        ("mất 2 lít", [200_000]),
        ("rượu mừng 1 chai", [1_000_000]),
        ("lì xì 5 chục", [50_000]),
    ],
)
def test_slang_units(text, expected):
    assert amounts(text) == expected


def test_unit_is_case_insensitive():
    assert amounts("Phở 50K") == [50_000]


# --- Số thập phân và phần đuôi sau đơn vị lớn ----------------------------------------


@pytest.mark.parametrize(
    "text, expected",
    [
        ("tiền nhà 1.5tr", [1_500_000]),
        ("tiền nhà 1,5 triệu", [1_500_000]),
        ("1tr2", [1_200_000]),
        ("1 triệu 2", [1_200_000]),
        ("2tr500", [2_500_000]),
        ("1 củ 2", [1_200_000]),
    ],
)
def test_decimal_and_trailing_digits(text, expected):
    assert amounts(text) == expected


def test_trailing_digit_not_applied_to_small_units():
    # "50k 2 bát" không phải 50.200đ.
    assert amounts("phở 50k 2 bát") == [50_000]


@pytest.mark.parametrize(
    "text, expected",
    [
        ("1 triệu 200 nghìn", [1_200_000]),
        ("2 củ 3 trăm", [2_300_000]),
        ("3 trăm nghìn", [300_000]),
    ],
)
def test_compound_amounts_are_summed(text, expected):
    assert amounts(text) == expected


# --- Rưỡi / nửa ------------------------------------------------------------------------


@pytest.mark.parametrize(
    "text, expected",
    [
        ("2 củ rưỡi", [2_500_000]),
        ("1 triệu rưỡi", [1_500_000]),
        ("trăm rưỡi", [150_000]),
        ("nghìn rưỡi", [1_500]),
        ("nửa triệu", [500_000]),
        ("nửa củ", [500_000]),
    ],
)
def test_half_prefix_and_suffix(text, expected):
    assert amounts(text) == expected


# --- Số bằng chữ ------------------------------------------------------------------------


@pytest.mark.parametrize(
    "text, expected",
    [
        ("hai trăm", [200_000]),
        ("ba củ", [3_000_000]),
        ("năm chục", [50_000]),
        ("mười lăm k", [15_000]),
        ("hai mươi lăm nghìn", [25_000]),
        ("ba mươi k", [30_000]),
        ("một triệu hai", [1_200_000]),
        ("triệu mốt", [1_100_000]),
        ("trăm tư", [140_000]),
        ("hai trăm năm mươi nghìn", [250_000]),
        ("hai trăm rưỡi", [250_000]),
    ],
)
def test_number_words(text, expected):
    assert amounts(text) == expected


# --- Số không có đơn vị ---------------------------------------------------------------


@pytest.mark.parametrize(
    "text, expected",
    [
        ("phở 50000", [50_000]),
        ("phở 50.000", [50_000]),
        ("phở 50,000đ", [50_000]),
        ("phở 50.000 đồng", [50_000]),
        ("phở 45000 vnd", [45_000]),
        ("tiền nhà 3.500.000", [3_500_000]),
    ],
)
def test_plain_numbers(text, expected):
    assert amounts(text) == expected


@pytest.mark.parametrize("text", ["mua 2 bát phở", "phòng 302", "năm nay", "không mua gì"])
def test_small_bare_numbers_and_plain_words_are_not_money(text):
    assert amounts(text) == []


# --- Ranh giới từ -----------------------------------------------------------------------


@pytest.mark.parametrize("text", ["chạy 5 km", "mua 2 kg gạo", "ăn 2 mì"])
def test_unit_must_be_whole_word(text):
    assert amounts(text) == []


# --- context_exclusions: thể tích / số lượng, không phải tiền --------------------------


@pytest.mark.parametrize(
    "text",
    [
        "đổ 2 lít xăng",
        "mua 1 lít sữa",
        "mua 2 lít mật ong",
        "mua 2 chai nước mắm",
        "uống 1 xị rượu",
        "mua 1 chục trứng",
    ],
)
def test_volume_or_quantity_is_not_money(text):
    assert amounts(text) == []


def test_exclusion_only_checks_the_word_right_after_unit():
    # "lít" không có từ loại trừ ngay sau -> là tiền, dù câu có chữ "xăng" ở chỗ khác.
    assert amounts("đổ xăng mất 2 lít") == [200_000]


def test_volume_does_not_hide_real_amount():
    assert amounts("đổ 2 lít xăng hết 50k") == [50_000]


# --- Nhiều giao dịch & vị trí -----------------------------------------------------------


def test_multiple_amounts_in_one_sentence():
    text = "sáng ăn phở 50k, đổ xăng 80 cành, mua thuốc 120 nghìn"
    assert amounts(text) == [50_000, 80_000, 120_000]


def test_match_positions_point_to_amount_text():
    text = normalize("Ăn phở 50k rồi cafe 2 củ rưỡi")
    spans = [text[m.start : m.end] for m in parse_amounts(text)]
    assert spans == ["50k", "2 củ rưỡi"]


def test_normalize_lowercases_and_composes_unicode():
    decomposed = "Phở 50K"  # "Phở" dạng NFD
    assert normalize(decomposed) == "phở 50k"
