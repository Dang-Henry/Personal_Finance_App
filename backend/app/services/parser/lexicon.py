"""Nạp dictionaries.json một lần và chuẩn bị sẵn cấu trúc tra cứu cho parser.

Mọi cụm từ được tách thành tuple token đã chuẩn hoá, để so khớp theo nguyên từ
("be" không khớp vào "beef", "tấm" không khớp "tầm").
"""

import json
import re
import unicodedata
from collections.abc import Sequence
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

DICTIONARY_PATH = Path(__file__).with_name("dictionaries.json")

# Token: số (cho phép dấu . , phân cách), một từ (chữ Unicode), hoặc một ký tự khác.
TOKEN_RE = re.compile(r"\d+(?:[.,]\d+)*|[^\W\d_]+|\S")

Phrase = tuple[str, ...]

TIME_OFFSETS = {"today": 0, "yesterday": -1, "two_days_ago": -2}


def normalize(text: str) -> str:
    """Chữ thường + Unicode NFC (STT/OCR có thể trả về dấu ở dạng tổ hợp NFD)."""
    return unicodedata.normalize("NFC", text).lower()


def split_words(phrase: str) -> Phrase:
    return tuple(TOKEN_RE.findall(normalize(phrase)))


def contains_phrase(words: Sequence[str], phrase: Phrase) -> bool:
    n = len(phrase)
    return any(tuple(words[i : i + n]) == phrase for i in range(len(words) - n + 1))


@dataclass(frozen=True)
class CategoryDef:
    code: str
    keywords: tuple[Phrase, ...]


@dataclass(frozen=True)
class Lexicon:
    multipliers: dict[str, int]
    half_suffix: frozenset[str]
    half_prefix: frozenset[str]
    currency_suffix: frozenset[str]
    number_words: dict[str, int]
    # unit -> các cụm từ cho biết đây là thể tích/số lượng, không phải tiền.
    exclusions: dict[str, tuple[Phrase, ...]]
    categories: tuple[CategoryDef, ...]
    brands: frozenset[Phrase]
    # (offset ngày, cụm từ), sắp cụm dài trước.
    time_phrases: tuple[tuple[int, Phrase], ...]
    signals: dict[str, tuple[Phrase, ...]]
    receipt_total: tuple[Phrase, ...]
    receipt_ignore: tuple[Phrase, ...]
    note_leading: tuple[Phrase, ...]
    note_trailing: tuple[Phrase, ...]


def _phrases(items: Sequence[str]) -> tuple[Phrase, ...]:
    return tuple(split_words(p) for p in items)


@lru_cache(maxsize=1)
def load_lexicon() -> Lexicon:
    data = json.loads(DICTIONARY_PATH.read_text(encoding="utf-8"))
    slang = data["currency_slang"]
    time_phrases = [
        (TIME_OFFSETS[key], p)
        for key, items in data["time_keywords"].items()
        for p in _phrases(items)
    ]
    return Lexicon(
        multipliers={normalize(k): v for k, v in slang["multipliers"].items()},
        half_suffix=frozenset(normalize(w) for w in slang["half_suffix"]),
        half_prefix=frozenset(normalize(w) for w in slang["half_prefix"]),
        currency_suffix=frozenset(normalize(w) for w in slang["currency_suffix"]),
        number_words={normalize(k): v for k, v in slang["number_words"].items()},
        exclusions={
            normalize(unit): _phrases(items)
            for unit, items in slang.get("context_exclusions", {}).items()
        },
        categories=tuple(
            CategoryDef(code=c["id"], keywords=_phrases(c["keywords"])) for c in data["categories"]
        ),
        brands=frozenset(_phrases(data.get("brand_keywords", []))),
        time_phrases=tuple(sorted(time_phrases, key=lambda tp: -len(tp[1]))),
        signals={
            name: _phrases(items)
            for name, items in data.get("complexity_signals", {}).items()
            if not name.startswith("_")
        },
        receipt_total=_phrases(data["receipt"]["total_keywords"]),
        receipt_ignore=_phrases(data["receipt"]["ignore_keywords"]),
        note_leading=_phrases(data["note_stopwords"]["leading"]),
        note_trailing=_phrases(data["note_stopwords"]["trailing"]),
    )
