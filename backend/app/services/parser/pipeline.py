"""Điểm vào của bộ parser Regex: text sạch (voice/text/OCR) -> danh sách giao dịch + định tuyến.

route:
- "ok":          Regex tự tin, lưu luôn.
- "ask_user":    thiếu số tiền ("đổ 2 lít xăng"): app hỏi người dùng, KHÔNG gọi AI.
- "ai_fallback": câu phức tạp hoặc confidence < ngưỡng: gửi sang Gemini Flash.
"""

from dataclasses import dataclass, field
from typing import Literal

from app.core.config import settings
from app.services.parser.categorizer import categorize
from app.services.parser.confidence import (
    SCORE_COMPLEX,
    detect_signals,
    transaction_confidence,
)
from app.services.parser.lexicon import TOKEN_RE, Phrase, contains_phrase, load_lexicon, normalize
from app.services.parser.receipt import find_receipt_total
from app.services.parser.splitter import split_segments

CONFIDENCE_THRESHOLD = settings.parser_confidence_threshold
RECEIPT_CONFIDENCE = 0.9
SIGNAL_RECEIPT_NO_TOTAL = "receipt_total_not_found"

Route = Literal["ok", "ask_user", "ai_fallback"]
InputMethod = Literal["voice", "ocr", "text"]


@dataclass(frozen=True)
class ParsedTransaction:
    amount: int | None
    category_code: str
    note: str
    date_offset_days: int
    confidence_score: float
    parsed_by: str = "regex"


@dataclass(frozen=True)
class ParseResult:
    transactions: list[ParsedTransaction]
    route: Route
    signals: list[str] = field(default_factory=list)

    @property
    def confidence_score(self) -> float:
        return min((t.confidence_score for t in self.transactions), default=0.0)

    @property
    def requires_ai_fallback(self) -> bool:
        return self.route == "ai_fallback"


def parse(raw_input: str, input_method: InputMethod = "text") -> ParseResult:
    if input_method == "ocr":
        return _parse_receipt(raw_input)

    text = normalize(raw_input).strip()
    if not text:
        return ParseResult(transactions=[], route="ask_user")

    signals = detect_signals(text)
    offset = detect_date_offset(text)
    transactions = []
    for seg in split_segments(text):
        category = categorize(seg.description)
        transactions.append(
            ParsedTransaction(
                amount=seg.amount,
                category_code=category.code,
                note=_note(seg.description),
                date_offset_days=offset,
                confidence_score=transaction_confidence(
                    amount=seg.amount,
                    category_is_fallback=category.is_fallback,
                    has_signals=bool(signals),
                ),
            )
        )
    return ParseResult(
        transactions=transactions, route=_route(transactions, signals), signals=signals
    )


def detect_date_offset(text: str) -> int:
    """0 = hôm nay, -1 = hôm qua, -2 = hôm kia. Áp cho mọi giao dịch trong câu."""
    words = TOKEN_RE.findall(normalize(text))
    for offset, phrase in load_lexicon().time_phrases:
        if contains_phrase(words, phrase):
            return offset
    return 0


def _route(transactions: list[ParsedTransaction], signals: list[str]) -> Route:
    if signals:
        return "ai_fallback"
    if any(t.amount is None for t in transactions):
        return "ask_user"
    if any(t.confidence_score < CONFIDENCE_THRESHOLD for t in transactions):
        return "ai_fallback"
    return "ok"


def _parse_receipt(raw_input: str) -> ParseResult:
    lines = [line.strip() for line in raw_input.splitlines() if line.strip()]
    note = lines[0] if lines else ""
    category = categorize(raw_input)
    amount = find_receipt_total(raw_input)
    if amount is None:
        tx = ParsedTransaction(None, category.code, note, 0, SCORE_COMPLEX)
        return ParseResult([tx], route="ai_fallback", signals=[SIGNAL_RECEIPT_NO_TOTAL])
    tx = ParsedTransaction(amount, category.code, note, 0, RECEIPT_CONFIDENCE)
    return ParseResult([tx], route="ok")


def _note(description: str) -> str:
    """Ghi chú gọn: bỏ cụm thời gian và từ nối/đệm ở đầu, cuối."""
    lex = load_lexicon()
    words = list(TOKEN_RE.findall(description))
    for _, phrase in lex.time_phrases:
        words = _remove_phrase(words, phrase)
    words = _strip_edges(words, lex.note_leading, from_start=True)
    words = _strip_edges(words, lex.note_trailing, from_start=False)
    return " ".join(words)


def _remove_phrase(words: list[str], phrase: Phrase) -> list[str]:
    n, out, i = len(phrase), [], 0
    while i < len(words):
        if tuple(words[i : i + n]) == phrase:
            i += n
        else:
            out.append(words[i])
            i += 1
    return out


def _strip_edges(words: list[str], phrases: tuple[Phrase, ...], *, from_start: bool) -> list[str]:
    changed = True
    while changed and words:
        changed = False
        for p in phrases:
            n = len(p)
            edge = words[:n] if from_start else words[-n:]
            if tuple(edge) == p and n <= len(words):
                words = words[n:] if from_start else words[:-n]
                changed = True
                break
    return words
