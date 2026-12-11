"""Test hành vi riêng của từng thành phần parser (ngoài 30 case chuẩn)."""

from app.services.parser.categorizer import categorize
from app.services.parser.confidence import detect_signals
from app.services.parser.money import parse_amounts
from app.services.parser.pipeline import parse
from app.services.parser.splitter import split_segments


def amounts(text):
    return [m.amount for m in parse_amounts(text)]


# --- money: từ loại trừ đứng TRƯỚC số lượng -----------------------------------------------


def test_exclusion_word_before_quantity_marks_volume():
    assert amounts("mua hộp sữa 1 lít ở circle k giá 72k") == [72_000]


def test_unrelated_word_before_quantity_keeps_money():
    assert amounts("đổ xăng mất 2 lít") == [200_000]


# --- splitter ---------------------------------------------------------------------------


def test_split_by_amount_positions_not_by_connector_words():
    segs = split_segments("ăn phở với bạn 50k")
    assert [s.amount for s in segs] == [50_000]


def test_text_after_last_amount_joins_last_segment():
    segs = split_segments("mua 3 ly 45k khao team")
    assert segs[-1].description.endswith("khao team")


def test_no_amount_gives_single_segment_without_amount():
    segs = split_segments("đổ 2 lít xăng")
    assert [(s.amount, s.description) for s in segs] == [(None, "đổ 2 lít xăng")]


# --- categorizer ------------------------------------------------------------------------


def test_longest_keyword_wins_over_its_substring():
    assert categorize("ăn bánh mì").code == "an_uong"
    assert categorize("mua trà sữa").code == "an_uong"  # không bị "sữa" kéo về tạp hoá


def test_brand_beats_generic_keyword_of_same_length():
    assert categorize("trà sữa phúc long").code == "ca_phe_giai_tri"


def test_keyword_must_be_whole_word():
    # "be" (di chuyển) không được khớp bên trong "beef".
    assert categorize("mua beef").code == "khac"


def test_no_keyword_falls_back_to_khac():
    assert categorize("phí công chứng").code == "khac"


# --- confidence signals -----------------------------------------------------------------


def test_signals_are_whole_phrase_matches():
    assert detect_signals("ăn cơm tấm") == []  # "tấm" khác "tầm"
    assert "estimate" in detect_signals("hết tầm 50k")


# --- pipeline: thiếu số tiền -> hỏi người dùng, không gọi AI -------------------------------


def test_missing_amount_asks_user_instead_of_ai():
    result = parse("đổ 2 lít xăng", input_method="voice")
    assert [t.amount for t in result.transactions] == [None]
    assert result.transactions[0].category_code == "di_chuyen"
    assert result.route == "ask_user"
    assert result.requires_ai_fallback is False


def test_ocr_without_total_line_goes_to_ai():
    result = parse("QUAN ABC\nBun bo 45.000\nTra da 5.000", input_method="ocr")
    assert result.requires_ai_fallback is True
