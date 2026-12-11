"""GET /categories trên Postgres thật."""

import uuid

import pytest
from sqlalchemy import select

from app.models import Category, User


@pytest.fixture
def headers():
    return {"X-Device-ID": str(uuid.uuid4())}


def user_of(db, headers) -> User:
    return db.scalar(select(User).where(User.device_id == headers["X-Device-ID"]))


def add_custom(db, user, name) -> Category:
    cat = Category(user_id=user.id, name=name, keywords=[], is_fixed=False)
    db.add(cat)
    db.commit()
    return cat


def test_lists_system_categories_with_fields(client, headers, categories):
    resp = client.get("/categories", headers=headers)
    assert resp.status_code == 200
    body = resp.json()

    by_code = {c["code"]: c for c in body}
    assert set(categories) <= set(by_code)
    assert by_code["an_uong"] == {
        "id": categories["an_uong"],
        "code": "an_uong",
        "name": "Ăn uống",
        "is_fixed": False,
    }
    assert by_code["nha_cua_hoa_don"]["is_fixed"] is True


def test_includes_own_custom_category_but_not_others(client, headers, categories, db_session):
    client.get("/users/me", headers=headers)
    mine = add_custom(db_session, user_of(db_session, headers), "Nuôi mèo")

    other_headers = {"X-Device-ID": str(uuid.uuid4())}
    client.get("/users/me", headers=other_headers)
    theirs = add_custom(db_session, user_of(db_session, other_headers), "Câu cá")

    ids = {c["id"] for c in client.get("/categories", headers=headers).json()}
    assert mine.id in ids
    assert theirs.id not in ids


def test_system_categories_come_first(client, headers, categories, db_session):
    client.get("/users/me", headers=headers)
    add_custom(db_session, user_of(db_session, headers), "Nuôi mèo")
    body = client.get("/categories", headers=headers).json()
    assert body[-1]["name"] == "Nuôi mèo"
    assert body[-1]["code"] is None


def test_requires_device_header(client):
    assert client.get("/categories").status_code == 401
