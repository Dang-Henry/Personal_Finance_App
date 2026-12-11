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


_WORD_RE = re.compile(r"[^\W\d_]+")
# Dấu thanh (huyền, sắc, ngã, hỏi, nặng) ở dạng ký tự tổ hợp NFD.
_TONE_MARKS = frozenset("̣̀́̃̉")
_VOWELS = frozenset("aăâeêioôơuưy")
_MODIFIED_VOWELS = frozenset("ăâêôơư")


def normalize(text: str) -> str:
    """Chữ thường + Unicode NFC + vị trí dấu thanh thống nhất.

    STT/OCR có thể trả dấu ở dạng tổ hợp NFD, và người Việt viết cả kiểu cũ ("hoá", "khoẻ",
    "thuỷ") lẫn kiểu mới ("hóa", "khỏe", "thủy"). Mọi từ đều được đưa về kiểu mới, và độ dài
    chuỗi không đổi (vị trí số tiền tính trên chuỗi đã chuẩn hoá vẫn đúng).
    """
    text = unicodedata.normalize("NFC", text).lower()
    return _WORD_RE.sub(lambda m: _place_tone(m.group()), text)


def _place_tone(word: str) -> str:
    decomposed = unicodedata.normalize("NFD", word)
    tones = [c for c in decomposed if c in _TONE_MARKS]
    if len(tones) != 1:
        return word  # không dấu thanh (hoặc không phải từ tiếng Việt chuẩn): giữ nguyên
    base = unicodedata.normalize("NFC", "".join(c for c in decomposed if c not in _TONE_MARKS))
    target = _tone_position(base)
    if target is None:
        return word
    marked = base[: target + 1] + tones[0] + base[target + 1 :]
    return unicodedata.normalize("NFC", marked)


def _tone_position(base: str) -> int | None:
    """Vị trí nguyên âm mang dấu thanh trong âm tiết (đã bỏ dấu thanh), theo kiểu mới."""
    start = 0
    while start < len(base) and base[start] not in _VOWELS:
        start += 1
    # "qu" và "gi" + nguyên âm: u / i thuộc phụ âm đầu ("quả", "giá"), trừ "gì".
    if (
        start < len(base) - 1
        and (
            (base[start] == "u" and base[start - 1 : start] == "q")
            or (base[start] == "i" and base[start - 1 : start] == "g")
        )
        and base[start + 1] in _VOWELS
    ):
        start += 1
    end = start
    while end < len(base) and base[end] in _VOWELS:
        end += 1
    cluster = range(start, end)
    if not cluster:
        return None

    modified = [i for i in cluster if base[i] in _MODIFIED_VOWELS]
    if modified:
        return modified[-1]  # "được" -> ơ, "tiền" -> ê, "mưa" -> ư
    if end < len(base):
        return cluster[-1]  # có phụ âm cuối: "hoàng", "toán"
    if len(cluster) == 3:
        return cluster[1]  # "ngoài", "xoáy"
    return cluster[0]  # âm tiết mở 1–2 nguyên âm: "hóa", "khỏe", "thủy", "của"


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
