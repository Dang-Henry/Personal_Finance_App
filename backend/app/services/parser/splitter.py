"""Tách câu thành từng giao dịch theo VỊ TRÍ SỐ TIỀN, không theo từ nối.

Mỗi số tiền là một giao dịch; mô tả là đoạn chữ từ sau số tiền trước đến số tiền này.
Phần chữ sau số tiền cuối cùng ("... 45k khao team") gộp vào giao dịch cuối.
Nhờ vậy "ăn phở với bạn 50k" vẫn là 1 giao dịch dù có chữ "với".
"""

import re
from dataclasses import dataclass

from app.services.parser.lexicon import normalize
from app.services.parser.money import parse_amounts

_SPACES_RE = re.compile(r"\s+")
_EDGE_PUNCT = " ,;:.-\n\t"


@dataclass(frozen=True)
class Segment:
    description: str  # đoạn chữ mô tả, đã bỏ phần số tiền
    amount: int | None


def split_segments(text: str) -> list[Segment]:
    norm = normalize(text)
    matches = parse_amounts(norm)
    if not matches:
        return [Segment(description=_clean(norm), amount=None)]

    segments: list[Segment] = []
    prev_end = 0
    for idx, m in enumerate(matches):
        is_last = idx == len(matches) - 1
        tail = norm[m.end :] if is_last else ""
        description = _clean(f"{norm[prev_end : m.start]} {tail}")
        segments.append(Segment(description=description, amount=m.amount))
        prev_end = m.end
    return segments


def _clean(text: str) -> str:
    return _SPACES_RE.sub(" ", text).strip(_EDGE_PUNCT)
