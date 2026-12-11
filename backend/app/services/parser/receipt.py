"""Đọc số tiền từ text OCR hoá đơn: lấy dòng tổng, bỏ tạm tính / tiền khách đưa / tiền thừa."""

from app.services.parser.lexicon import TOKEN_RE, contains_phrase, load_lexicon, normalize
from app.services.parser.money import parse_amounts


def find_receipt_total(text: str) -> int | None:
    lex = load_lexicon()
    lines = [normalize(line) for line in text.splitlines() if line.strip()]
    words_by_line = [TOKEN_RE.findall(line) for line in lines]

    # Duyệt từ khoá theo thứ tự ưu tiên; mỗi từ khoá quét từ cuối hoá đơn lên.
    for keyword in lex.receipt_total:
        for line, words in zip(reversed(lines), reversed(words_by_line), strict=True):
            if not contains_phrase(words, keyword):
                continue
            if any(contains_phrase(words, ignore) for ignore in lex.receipt_ignore):
                continue
            amounts = parse_amounts(line)
            if amounts:
                return amounts[-1].amount
    return None
