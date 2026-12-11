"""Fixture dùng Postgres thật (docker compose). Mỗi test chạy trong 1 transaction và rollback
khi xong, nên DB sạch giữa các test mà không cần mock."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.db import engine, get_db
from app.main import app


@pytest.fixture
def db_session():
    with engine.connect() as conn:
        outer = conn.begin()
        # commit() trong code app chỉ commit savepoint; outer.rollback() xoá sạch.
        session = Session(
            bind=conn, join_transaction_mode="create_savepoint", expire_on_commit=False
        )
        try:
            yield session
        finally:
            session.close()
            outer.rollback()


@pytest.fixture
def categories(db_session) -> dict[str, int]:
    """Seed danh mục hệ thống (idempotent) và trả về map code -> id."""
    from sqlalchemy import select

    from app.models import Category
    from app.services.category_seed import seed_categories

    seed_categories(db_session)
    rows = db_session.execute(
        select(Category.code, Category.id).where(Category.user_id.is_(None))
    ).all()
    return {code: id_ for code, id_ in rows}


@pytest.fixture
def client(db_session):
    app.dependency_overrides[get_db] = lambda: db_session
    try:
        with TestClient(app) as c:
            yield c
    finally:
        app.dependency_overrides.clear()
