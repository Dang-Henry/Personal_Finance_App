"""Seed danh mục hệ thống (user_id = NULL) từ dictionaries.json vào bảng categories.

Chạy: `python -m app.services.category_seed`. Chạy lại an toàn: cập nhật theo `code`.
"""

import json

from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.models import Category
from app.services.parser.lexicon import DICTIONARY_PATH, normalize


def system_category_rows() -> list[dict]:
    data = json.loads(DICTIONARY_PATH.read_text(encoding="utf-8"))
    return [
        {
            "code": c["id"],
            "user_id": None,
            "name": c["name"],
            "is_fixed": bool(c["is_fixed"]),
            "keywords": [normalize(k).strip() for k in c["keywords"]],
        }
        for c in data["categories"]
    ]


def seed_categories(db: Session) -> int:
    rows = system_category_rows()
    stmt = insert(Category).values(rows)
    stmt = stmt.on_conflict_do_update(
        index_elements=[Category.code],
        set_={
            "name": stmt.excluded.name,
            "is_fixed": stmt.excluded.is_fixed,
            "keywords": stmt.excluded.keywords,
        },
    )
    db.execute(stmt)
    db.commit()
    return len(rows)


if __name__ == "__main__":
    from app.core.db import SessionLocal

    with SessionLocal() as session:
        print(f"Seeded {seed_categories(session)} system categories")
