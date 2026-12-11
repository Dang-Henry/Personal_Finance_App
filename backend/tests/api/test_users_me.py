import uuid

from sqlalchemy import func, select, text

from app.models import User


def new_device_id() -> str:
    return str(uuid.uuid4())


def test_health_and_swagger_are_served(client):
    assert client.get("/health").json() == {"status": "ok"}
    assert client.get("/docs").status_code == 200
    assert "/users/me" in client.get("/openapi.json").json()["paths"]


def test_me_without_device_header_is_401(client):
    assert client.get("/users/me").status_code == 401


def test_me_creates_anonymous_user_on_first_call(client, db_session):
    device_id = new_device_id()
    resp = client.get("/users/me", headers={"X-Device-ID": device_id})

    assert resp.status_code == 200
    body = resp.json()
    assert body["device_id"] == device_id
    assert body["auth_provider"] == "anonymous"
    assert body["monthly_income"] == 0
    assert body["timezone"] == "Asia/Ho_Chi_Minh"
    stored = db_session.scalar(select(User).where(User.device_id == device_id))
    assert stored is not None and str(stored.id) == body["id"]


def test_me_returns_same_user_on_repeat_calls(client, db_session):
    headers = {"X-Device-ID": new_device_id()}
    first = client.get("/users/me", headers=headers).json()
    second = client.get("/users/me", headers=headers).json()

    assert first["id"] == second["id"]
    count = db_session.scalar(
        select(func.count()).select_from(User).where(User.device_id == headers["X-Device-ID"])
    )
    assert count == 1


def test_db_sessions_run_in_utc(db_session):
    assert db_session.execute(text("SHOW timezone")).scalar() == "UTC"
