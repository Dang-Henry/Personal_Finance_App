"""Xếp danh mục bằng từ khoá trong dictionaries.json.

- Khớp theo nguyên từ, ưu tiên cụm dài nhất tại mỗi vị trí ("trà sữa" thắng "sữa",
  "bánh mì" thắng "mì").
- Điểm danh mục = tổng số token đã khớp; từ khoá thương hiệu (brand_keywords) tính gấp đôi,
  nên "trà sữa phúc long" về Cà phê & Giải trí.
- Bằng điểm thì danh mục xuất hiện trước thắng. Không khớp gì thì về "khac".
"""

from collections import defaultdict
from dataclasses import dataclass
from functools import lru_cache

from app.services.parser.lexicon import TOKEN_RE, Phrase, load_lexicon, normalize

FALLBACK_CODE = "khac"
BRAND_WEIGHT = 2


@dataclass(frozen=True)
class CategoryMatch:
    code: str
    score: int
    keywords: tuple[str, ...]

    @property
    def is_fallback(self) -> bool:
        return self.code == FALLBACK_CODE


@lru_cache(maxsize=1)
def _keyword_index() -> dict[str, tuple[tuple[Phrase, str], ...]]:
    """Từ đầu tiên -> các (cụm từ khoá, mã danh mục), cụm dài trước."""
    index: dict[str, list[tuple[Phrase, str]]] = defaultdict(list)
    for category in load_lexicon().categories:
        for phrase in category.keywords:
            if phrase:
                index[phrase[0]].append((phrase, category.code))
    return {w: tuple(sorted(items, key=lambda it: -len(it[0]))) for w, items in index.items()}


def categorize(text: str) -> CategoryMatch:
    brands = load_lexicon().brands
    index = _keyword_index()
    words = TOKEN_RE.findall(normalize(text))

    scores: dict[str, int] = defaultdict(int)
    first_seen: dict[str, int] = {}
    hits: list[str] = []
    i = 0
    while i < len(words):
        for phrase, code in index.get(words[i], ()):
            if tuple(words[i : i + len(phrase)]) == phrase:
                scores[code] += len(phrase) * (BRAND_WEIGHT if phrase in brands else 1)
                first_seen.setdefault(code, i)
                hits.append(" ".join(phrase))
                i += len(phrase)
                break
        else:
            i += 1

    if not scores:
        return CategoryMatch(code=FALLBACK_CODE, score=0, keywords=())
    best = max(scores, key=lambda c: (scores[c], -first_seen[c]))
    return CategoryMatch(code=best, score=scores[best], keywords=tuple(hits))
