"""Chuẩn hoá số tiền tiếng Việt: "50k", "80 cành", "2 củ rưỡi", "1tr2", "hai trăm năm mươi nghìn"...

Kết quả là danh sách AmountMatch theo thứ tự xuất hiện. `start`/`end` là vị trí ký tự trong
`normalize(text)` (chữ thường, NFC), để splitter cắt câu theo đúng chỗ có số tiền.

Quy tắc chính:
- `<số> <đơn vị>`: nhân với hệ số trong dictionaries.json. Số có 1–2 chữ số sau dấu . , trước
  đơn vị là số thập phân ("1.5tr"); nhóm 3 chữ số là phân cách hàng nghìn.
- Phần đuôi sau đơn vị lớn (>= 100.000): "1tr2" = 1.200.000, "2tr500" = 2.500.000,
  "triệu mốt" = 1.100.000. Không áp cho đơn vị nhỏ, để "50k 2 bát" vẫn là 50.000.
- `rưỡi` đứng sau: cộng nửa đơn vị. `nửa` đứng trước: nhân 0,5.
- Cụm liền nhau với đơn vị nhỏ dần thì cộng dồn: "1 triệu 200 nghìn", "hai trăm năm mươi nghìn".
- context_exclusions: "2 lít xăng", "1 chục trứng" là thể tích/số lượng, không phải tiền.
- Số không có đơn vị chỉ được coi là tiền khi >= 1.000 hoặc có hậu tố đ/đồng/vnd.
"""

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

from app.services.parser.lexicon import TOKEN_RE, Lexicon, load_lexicon, normalize

__all__ = ["AmountMatch", "normalize", "parse_amounts"]

TRAILING_MIN_UNIT = 100_000
PLAIN_MIN_AMOUNT = 1_000
TEN = "mười"
TENS_MARKER = "mươi"
# Dạng số chỉ dùng ở hàng đơn vị phía sau ("hai mươi lăm", "triệu mốt", "trăm tư").
TAIL_ONLY_WORDS = frozenset({"mốt", "lăm", "tư"})
# "3 trăm nghìn", "5 chục nghìn": chữ nghìn chỉ nhắc lại đơn vị, không nhân thêm.
REDUNDANT_THOUSAND_AFTER = frozenset({"trăm", "chục"})


@dataclass(frozen=True)
class AmountMatch:
    amount: int
    start: int
    end: int


@dataclass(frozen=True)
class _Token:
    text: str
    start: int
    end: int

    @property
    def is_number(self) -> bool:
        return self.text[0].isdigit()


@dataclass(frozen=True)
class _Term:
    value: Decimal
    unit: int | None
    first: int  # chỉ số token đầu
    stop: int  # chỉ số token ngay sau cụm
    excluded: bool = False


def parse_amounts(text: str) -> list[AmountMatch]:
    lex = load_lexicon()
    tokens = [_Token(m.group(), m.start(), m.end()) for m in TOKEN_RE.finditer(normalize(text))]
    parser = _Parser(tokens, lex)

    results: list[AmountMatch] = []
    i = 0
    while i < len(tokens):
        term = parser.term(i)
        if term is None:
            i += 1
            continue
        if term.excluded:
            i = term.stop
            continue

        total, stop, smallest_unit = term.value, term.stop, term.unit
        while smallest_unit is not None:
            nxt = parser.term(stop)
            if nxt is None or nxt.excluded or nxt.unit is None or nxt.unit >= smallest_unit:
                break
            total += nxt.value
            stop, smallest_unit = nxt.stop, nxt.unit

        results.append(
            AmountMatch(
                amount=int(total.quantize(Decimal(1), rounding=ROUND_HALF_UP)),
                start=tokens[term.first].start,
                end=tokens[stop - 1].end,
            )
        )
        i = stop
    return results


class _Parser:
    def __init__(self, tokens: list[_Token], lex: Lexicon) -> None:
        self.tokens = tokens
        self.lex = lex

    def _text(self, i: int) -> str | None:
        return self.tokens[i].text if i < len(self.tokens) else None

    def _is_unit(self, i: int) -> bool:
        return self._text(i) in self.lex.multipliers

    # --- Một cụm số tiền -----------------------------------------------------------------

    def term(self, i: int) -> _Term | None:
        if i >= len(self.tokens):
            return None
        tok = self.tokens[i]

        # Xác định số lượng đứng trước đơn vị.
        qty: Decimal | None = None
        j = i
        if tok.text in self.lex.half_prefix and self._is_unit(i + 1):
            qty, j = Decimal("0.5"), i + 1
        elif tok.is_number:
            j = i + 1
            if not self._is_unit(j):
                return self._plain_number(i)
            qty = _digits_before_unit(tok.text)
        else:
            words = self._number_words(i, allow_tail=False)
            if words is not None:
                value, _, j = words
                if not self._is_unit(j):
                    return None
                qty = Decimal(value)

        if qty is None:
            # Đơn vị đứng một mình chỉ hợp lệ khi có phần đuôi: "trăm rưỡi", "triệu mốt".
            if not self._is_unit(i) or not self._has_bare_unit_tail(i + 1, tok.text):
                return None
            qty, j = Decimal(1), i

        unit_text = self.tokens[j].text
        unit = self.lex.multipliers[unit_text]
        k = j + 1

        excluded_stop = self._match_exclusion(unit_text, k)
        if excluded_stop is not None:
            return _Term(Decimal(0), unit, i, excluded_stop, excluded=True)
        if self._preceded_by_exclusion(unit_text, i):
            # "hộp sữa 1 lít": từ loại trừ đứng ngay trước số lượng.
            return _Term(Decimal(0), unit, i, k, excluded=True)

        if (
            unit_text in REDUNDANT_THOUSAND_AFTER
            and self.lex.multipliers.get(self._text(k) or "") == 1_000
        ):
            k += 1

        value = qty * unit
        if self._text(k) in self.lex.half_suffix:
            value += Decimal(unit) / 2
            k += 1
        elif unit >= TRAILING_MIN_UNIT:
            tail = self._trailing(k)
            if tail is not None:
                n, n_digits, k = tail
                value += Decimal(n) * unit / (10**n_digits)

        if self._text(k) in self.lex.currency_suffix:
            k += 1
        return _Term(value, unit, i, k)

    def _plain_number(self, i: int) -> _Term | None:
        value = _plain_integer(self.tokens[i].text)
        if value is None:
            return None
        if self._text(i + 1) in self.lex.currency_suffix:
            return _Term(Decimal(value), None, i, i + 2)
        if value < PLAIN_MIN_AMOUNT:
            return None
        return _Term(Decimal(value), None, i, i + 1)

    def _has_bare_unit_tail(self, k: int, unit_text: str) -> bool:
        if self._text(k) in self.lex.half_suffix:
            return True
        if self.lex.multipliers[unit_text] < TRAILING_MIN_UNIT:
            return False
        words = self._number_words(k, allow_tail=True)
        return words is not None and not self._is_unit(words[2])

    def _trailing(self, k: int) -> tuple[int, int, int] | None:
        """Phần đuôi sau đơn vị lớn: (giá trị, số chữ số, vị trí sau đuôi), hoặc None."""
        text = self._text(k)
        if text is None:
            return None
        if text.isdigit():
            if self._is_unit(k + 1):
                return None
            return int(text), len(text), k + 1
        words = self._number_words(k, allow_tail=True)
        if words is None or self._is_unit(words[2]):
            return None
        return words

    def _number_words(self, i: int, *, allow_tail: bool) -> tuple[int, int, int] | None:
        """Đọc số bằng chữ 1–99. Trả về (giá trị, số chữ số, vị trí sau cụm) hoặc None."""
        ones = self._ones(i, allow_tail=allow_tail)
        if self._text(i) == TEN:
            value, j = 10, i + 1
            unit_digit = self._ones(j, allow_tail=True)
            if unit_digit is not None:
                value, j = value + unit_digit, j + 1
            return value, 2, j
        if ones is None:
            return None
        if self._text(i + 1) == TENS_MARKER:
            value, j = ones * 10, i + 2
            unit_digit = self._ones(j, allow_tail=True)
            if unit_digit is not None:
                value, j = value + unit_digit, j + 1
            return value, 2, j
        return ones, 1, i + 1

    def _ones(self, i: int, *, allow_tail: bool) -> int | None:
        text = self._text(i)
        if text is None or text == TEN:
            return None
        if not allow_tail and text in TAIL_ONLY_WORDS:
            return None
        value = self.lex.number_words.get(text)
        return value if value is not None and 1 <= value <= 9 else None

    def _preceded_by_exclusion(self, unit_text: str, i: int) -> bool:
        for phrase in self.lex.exclusions.get(unit_text, ()):
            begin = i - len(phrase)
            if begin >= 0 and tuple(t.text for t in self.tokens[begin:i]) == phrase:
                return True
        return False

    def _match_exclusion(self, unit_text: str, k: int) -> int | None:
        for phrase in self.lex.exclusions.get(unit_text, ()):
            end = k + len(phrase)
            if end <= len(self.tokens) and tuple(t.text for t in self.tokens[k:end]) == phrase:
                return end
        return None


def _digits_before_unit(raw: str) -> Decimal:
    """Trước đơn vị: "1.5"/"1,5" là thập phân; "1.500" là phân cách hàng nghìn."""
    parts = raw.replace(",", ".").split(".")
    if len(parts) == 2 and len(parts[1]) in (1, 2):
        return Decimal(f"{parts[0]}.{parts[1]}")
    return Decimal("".join(parts))


def _plain_integer(raw: str) -> int | None:
    """Số không có đơn vị: chỉ nhận số nguyên hoặc nhóm 3 chữ số ("50.000", "3.500.000")."""
    parts = raw.replace(",", ".").split(".")
    if len(parts) > 1 and not all(len(p) == 3 for p in parts[1:]):
        return None
    return int("".join(parts))
