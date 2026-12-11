"""Chấm confidence_score cho từng giao dịch Regex bóc được.

Bảng điểm (ngưỡng AI fallback mặc định 0.8):
- Câu có tín hiệu phức tạp (chia tiền, "mỗi", giảm giá, trả hộ, ước lượng): 0.5 cho mọi
  giao dịch, vì Regex không tự làm phép tính / suy luận được.
- Không tìm thấy số tiền: 0.3 (pipeline sẽ hỏi người dùng, không gọi AI).
- Có số tiền nhưng không khớp danh mục nào ("khac"): 0.85, vẫn hợp lệ.
- Có số tiền và danh mục: 0.95.
"""

from app.services.parser.lexicon import TOKEN_RE, contains_phrase, load_lexicon, normalize

SCORE_MATCHED = 0.95
SCORE_UNKNOWN_CATEGORY = 0.85
SCORE_COMPLEX = 0.5
SCORE_MISSING_AMOUNT = 0.3


def detect_signals(text: str) -> list[str]:
    """Tên các nhóm tín hiệu phức tạp có trong câu, theo thứ tự trong từ điển."""
    words = TOKEN_RE.findall(normalize(text))
    return [
        name
        for name, phrases in load_lexicon().signals.items()
        if any(contains_phrase(words, p) for p in phrases)
    ]


def transaction_confidence(
    *, amount: int | None, category_is_fallback: bool, has_signals: bool
) -> float:
    if has_signals:
        return SCORE_COMPLEX
    if amount is None:
        return SCORE_MISSING_AMOUNT
    if category_is_fallback:
        return SCORE_UNKNOWN_CATEGORY
    return SCORE_MATCHED
