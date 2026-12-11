"""API giao dịch trên Postgres thật.

`/transactions/parse` dùng Gemini qua dependency `get_fallback_parser`. Ở đây thay bằng
`_ScriptedAi` (trả kết quả định sẵn) để kiểm luồng định tuyến của mình mà không gọi dịch vụ
trả phí; kết quả Gemini thật được kiểm ở tests/services/test_fallback_parser.py.
"""

import uuid
from datetime import date, timedelta

import pytest
from sqlalchemy import select

from app.api.deps import get_fallback_parser
from app.core.config import settings
from app.core.time import today_vn
from app.main import app
from app.models import Transaction, User
from app.services.ai.fallback_parser import AiUnavailableError
from app.services.parser.pipeline import ParsedTransaction

AI_DAILY_LIMIT = settings.ai_daily_limit_per_user


class _ScriptedAi:
    def __init__(self, result=None, error=None):
        self.result, self.error, self.calls = result or [], error, []

    def parse(self, raw_input, input_method):
        self.calls.append(raw_input)
        if self.error:
            raise self.error
        return self.result


@pytest.fixture
def headers():
    return {"X-Device-ID": str(uuid.uuid4())}


@pytest.fixture
def use_ai():
    def install(ai):
        app.dependency_overrides[get_fallback_parser] = lambda: ai
        return ai

    return install


def post_parse(client, headers, text, method="voice"):
    resp = client.post(
        "/transactions/parse", json={"raw_input": text, "input_method": method}, headers=headers
    )
    assert resp.status_code == 200, resp.text
    return resp.json()


def confirm(client, headers, items, raw="câu gốc", method="text"):
    return client.post(
        "/transactions/confirm",
        json={"raw_input": raw, "input_method": method, "transactions": items},
        headers=headers,
    )


def item(categories, *, amount=50_000, code="an_uong", day=None, parsed_by="regex", **extra):
    return {
        "amount": amount,
        "category_id": categories[code],
        "note": "ghi chú",
        "transaction_date": (day or today_vn()).isoformat(),
        "parsed_by": parsed_by,
        **extra,
    }


# --- /transactions/parse ------------------------------------------------------------------


def test_parse_simple_sentence_uses_regex_only(client, headers, categories, use_ai):
    ai = use_ai(_ScriptedAi())
    body = post_parse(client, headers, "sáng ăn phở 50k")

    [tx] = body["transactions"]
    assert tx["amount"] == 50_000
    assert tx["category_code"] == "an_uong"
    assert tx["category_id"] == categories["an_uong"]
    assert tx["parsed_by"] == "regex"
    assert tx["transaction_date"] == today_vn().isoformat()
    assert body["route"] == "ok"
    assert ai.calls == []


def test_parse_relative_date_uses_vietnam_calendar(client, headers, categories, use_ai):
    use_ai(_ScriptedAi())
    [tx] = post_parse(client, headers, "hôm qua đi nhậu hết 350k")["transactions"]
    assert tx["transaction_date"] == (today_vn() - timedelta(days=1)).isoformat()


def test_parse_complex_sentence_goes_to_ai(client, headers, categories, use_ai):
    text = "ăn lẩu 4 người hết 800k chia đều"
    ai = use_ai(
        _ScriptedAi(
            result=[ParsedTransaction(200_000, "an_uong", "lẩu chia 4", 0, 0.9, "ai_fallback")]
        )
    )
    body = post_parse(client, headers, text)

    assert ai.calls == [text]
    [tx] = body["transactions"]
    assert (tx["amount"], tx["parsed_by"], tx["category_id"]) == (
        200_000,
        "ai_fallback",
        categories["an_uong"],
    )
    assert body["route"] == "ok"
    assert body["ai_error"] is None


def test_parse_keeps_regex_result_when_ai_fails(client, headers, categories, use_ai):
    use_ai(_ScriptedAi(error=AiUnavailableError("timeout")))
    body = post_parse(client, headers, "ăn lẩu 4 người hết 800k chia đều")

    assert body["route"] == "ask_user"
    assert body["ai_error"]
    assert [t["parsed_by"] for t in body["transactions"]] == ["regex"]


def test_parse_without_ai_configured_asks_user(client, headers, categories, use_ai):
    use_ai(None)
    body = post_parse(client, headers, "mua 3 ly cà phê mỗi ly 45k")
    assert body["route"] == "ask_user"
    assert body["ai_error"]


def test_parse_missing_amount_asks_user_without_ai(client, headers, categories, use_ai):
    ai = use_ai(_ScriptedAi())
    body = post_parse(client, headers, "đổ 2 lít xăng")
    assert body["route"] == "ask_user"
    assert body["transactions"][0]["amount"] is None
    assert ai.calls == []


def test_parse_rejects_empty_input(client, headers, use_ai):
    use_ai(_ScriptedAi())
    resp = client.post(
        "/transactions/parse", json={"raw_input": "  ", "input_method": "text"}, headers=headers
    )
    assert resp.status_code == 422


# --- /transactions/confirm ----------------------------------------------------------------


def test_confirm_saves_raw_input_method_and_parser(client, headers, categories, db_session):
    resp = confirm(
        client,
        headers,
        [
            item(categories, amount=25_000),
            item(categories, amount=80_000, code="di_chuyen", parsed_by="ai_fallback"),
        ],
        raw="bánh mì 25k, đổ xăng 80k",
        method="voice",
    )
    assert resp.status_code == 201, resp.text
    ids = [uuid.UUID(t["id"]) for t in resp.json()]

    rows = db_session.scalars(select(Transaction).where(Transaction.id.in_(ids))).all()
    assert sorted(r.amount for r in rows) == [25_000, 80_000]
    assert {r.raw_input for r in rows} == {"bánh mì 25k, đổ xăng 80k"}
    assert {r.input_method for r in rows} == {"voice"}
    assert {r.parsed_by for r in rows} == {"regex", "ai_fallback"}
    assert all(isinstance(r.amount, int) for r in rows)


def test_confirm_is_idempotent_with_client_ids(client, headers, categories, db_session):
    client_id = str(uuid.uuid4())
    for _ in range(2):
        assert confirm(client, headers, [item(categories, id=client_id)]).status_code == 201
    count = db_session.scalars(
        select(Transaction).where(Transaction.id == uuid.UUID(client_id))
    ).all()
    assert len(count) == 1


@pytest.mark.parametrize("amount", [0, -5_000, 12.5, 10**12 + 1, 10**20])
def test_confirm_rejects_invalid_amount(client, headers, categories, amount):
    assert confirm(client, headers, [item(categories, amount=amount)]).status_code == 422


def test_confirm_accepts_amount_at_upper_limit(client, headers, categories):
    assert confirm(client, headers, [item(categories, amount=10**12)]).status_code == 201


def test_confirm_id_owned_by_another_user_is_409(client, headers, categories, db_session):
    taken = str(uuid.uuid4())
    assert confirm(client, headers, [item(categories, amount=11_000, id=taken)]).status_code == 201

    other = {"X-Device-ID": str(uuid.uuid4())}
    resp = confirm(client, other, [item(categories, amount=99_000, id=taken)])

    assert resp.status_code == 409
    assert taken in resp.json()["detail"]
    row = db_session.scalar(select(Transaction).where(Transaction.id == uuid.UUID(taken)))
    assert row.amount == 11_000  # dòng của user đầu không bị đụng tới


def test_confirm_conflict_saves_nothing_from_the_batch(client, headers, categories, db_session):
    taken = str(uuid.uuid4())
    confirm(client, headers, [item(categories, id=taken)])
    other = {"X-Device-ID": str(uuid.uuid4())}
    fresh = str(uuid.uuid4())

    resp = confirm(client, other, [item(categories, id=fresh), item(categories, id=taken)])

    assert resp.status_code == 409
    assert db_session.scalar(select(Transaction).where(Transaction.id == uuid.UUID(fresh))) is None


def test_confirm_rejects_duplicate_ids_in_one_batch(client, headers, categories):
    dup = str(uuid.uuid4())
    resp = confirm(client, headers, [item(categories, id=dup), item(categories, id=dup)])
    assert resp.status_code == 422


def test_confirm_rejects_unknown_category(client, headers, categories):
    bad = item(categories) | {"category_id": 999_999}
    assert confirm(client, headers, [bad]).status_code == 422


# --- GET /transactions --------------------------------------------------------------------


def test_list_filters_by_day_and_month(client, headers, categories):
    confirm(
        client,
        headers,
        [
            item(categories, amount=10_000, day=date(2026, 11, 30)),
            item(categories, amount=20_000, day=date(2026, 12, 1)),
            item(categories, amount=30_000, day=date(2026, 12, 31)),
            item(categories, amount=40_000, day=date(2027, 1, 1)),
        ],
    )
    month = client.get("/transactions", params={"month": "2026-12"}, headers=headers).json()
    assert sorted(t["amount"] for t in month) == [20_000, 30_000]

    day = client.get("/transactions", params={"date": "2026-11-30"}, headers=headers).json()
    assert [t["amount"] for t in day] == [10_000]


def test_list_defaults_to_current_vietnam_month(client, headers, categories):
    confirm(
        client,
        headers,
        [
            item(categories, amount=11_000),
            item(categories, amount=22_000, day=today_vn() - timedelta(days=40)),
        ],
    )
    amounts = [t["amount"] for t in client.get("/transactions", headers=headers).json()]
    assert amounts == [11_000]


def test_list_only_shows_own_transactions(client, headers, categories):
    confirm(client, headers, [item(categories, amount=77_000)])
    other = {"X-Device-ID": str(uuid.uuid4())}
    assert client.get("/transactions", headers=other).json() == []


def test_list_rejects_bad_month_format(client, headers):
    assert (
        client.get("/transactions", params={"month": "12-2026"}, headers=headers).status_code == 422
    )


def test_list_rejects_date_and_month_together(client, headers):
    resp = client.get(
        "/transactions", params={"date": "2026-11-30", "month": "2026-12"}, headers=headers
    )
    assert resp.status_code == 422


def test_parse_hides_raw_ai_error_from_client_but_logs_it(
    client, headers, categories, use_ai, caplog
):
    secret = "429 RESOURCE_EXHAUSTED quota for project pfa-prod-123"
    use_ai(_ScriptedAi(error=AiUnavailableError(secret)))
    with caplog.at_level("WARNING"):
        body = post_parse(client, headers, "ăn lẩu 4 người hết 800k chia đều")

    assert body["ai_error"]
    assert "429" not in body["ai_error"] and "pfa-prod-123" not in body["ai_error"]
    assert secret in caplog.text


# --- Giờ VN dùng chung (app/core/time.py) ----------------------------------------------------


def test_parse_date_uses_vietnam_time_not_user_timezone(
    client, headers, categories, use_ai, db_session
):
    use_ai(_ScriptedAi())
    client.get("/users/me", headers=headers)
    user = db_session.scalar(select(User).where(User.device_id == headers["X-Device-ID"]))
    user.timezone = "America/Los_Angeles"
    db_session.commit()

    before = today_vn()
    [tx] = post_parse(client, headers, "ăn phở 50k")["transactions"]
    after = today_vn()
    assert tx["transaction_date"] in {before.isoformat(), after.isoformat()}


# --- Hạn mức AI mỗi ngày -----------------------------------------------------------------------

COMPLEX = "ăn lẩu 4 người hết 800k chia đều"


def ai_result():
    return [ParsedTransaction(200_000, "an_uong", "lẩu chia 4", 0, 0.9, "ai_fallback")]


def test_ai_is_called_at_most_daily_limit_times(client, headers, categories, use_ai):
    ai = use_ai(_ScriptedAi(result=ai_result()))
    bodies = [post_parse(client, headers, COMPLEX) for _ in range(AI_DAILY_LIMIT + 1)]

    assert len(ai.calls) == AI_DAILY_LIMIT
    assert all(b["route"] == "ok" for b in bodies[:AI_DAILY_LIMIT])
    last = bodies[-1]
    assert last["route"] == "ask_user"
    assert "hết" in last["ai_error"] and str(AI_DAILY_LIMIT) in last["ai_error"]
    assert [t["parsed_by"] for t in last["transactions"]] == ["regex"]


def test_regex_parses_do_not_consume_ai_quota(client, headers, categories, use_ai):
    ai = use_ai(_ScriptedAi(result=ai_result()))
    for _ in range(AI_DAILY_LIMIT + 5):
        post_parse(client, headers, "ăn phở 50k")
    assert ai.calls == []
    assert post_parse(client, headers, COMPLEX)["route"] == "ok"


def test_failed_ai_calls_count_toward_quota(client, headers, categories, use_ai):
    ai = use_ai(_ScriptedAi(error=AiUnavailableError("503")))
    for _ in range(AI_DAILY_LIMIT + 2):
        post_parse(client, headers, COMPLEX)
    assert len(ai.calls) == AI_DAILY_LIMIT


def test_ai_quota_is_per_user(client, headers, categories, use_ai):
    ai = use_ai(_ScriptedAi(result=ai_result()))
    for _ in range(AI_DAILY_LIMIT + 1):
        post_parse(client, headers, COMPLEX)
    other = {"X-Device-ID": str(uuid.uuid4())}
    assert post_parse(client, other, COMPLEX)["route"] == "ok"
    assert len(ai.calls) == AI_DAILY_LIMIT + 1


# --- DELETE /transactions/{id} -------------------------------------------------------------------


def saved_id(client, headers, categories, **kw) -> str:
    resp = confirm(client, headers, [item(categories, **kw)])
    assert resp.status_code == 201
    return resp.json()[0]["id"]


def test_delete_own_transaction_returns_204(client, headers, categories, db_session):
    tx_id = saved_id(client, headers, categories)
    resp = client.delete(f"/transactions/{tx_id}", headers=headers)

    assert resp.status_code == 204
    assert resp.content == b""
    assert db_session.get(Transaction, uuid.UUID(tx_id)) is None


def test_delete_other_users_transaction_is_404_and_keeps_it(
    client, headers, categories, db_session
):
    tx_id = saved_id(client, headers, categories)
    other = {"X-Device-ID": str(uuid.uuid4())}

    assert client.delete(f"/transactions/{tx_id}", headers=other).status_code == 404
    assert db_session.get(Transaction, uuid.UUID(tx_id)) is not None


def test_delete_missing_transaction_is_404(client, headers):
    assert client.delete(f"/transactions/{uuid.uuid4()}", headers=headers).status_code == 404


def test_delete_twice_is_404_second_time(client, headers, categories):
    tx_id = saved_id(client, headers, categories)
    assert client.delete(f"/transactions/{tx_id}", headers=headers).status_code == 204
    assert client.delete(f"/transactions/{tx_id}", headers=headers).status_code == 404


def test_delete_rejects_malformed_id(client, headers):
    assert client.delete("/transactions/not-a-uuid", headers=headers).status_code == 422


def test_delete_updates_budget_summary(client, headers, categories):
    client.put(
        "/users/settings",
        json={"monthly_income": 8_000_000, "fixed_expenses": 0, "savings_goal": 0},
        headers=headers,
    )
    week = client.get("/budget/summary", headers=headers).json()
    day = date.fromisoformat(week["week_start"]) + timedelta(days=2)
    tx_id = saved_id(client, headers, categories, amount=70_000, day=day)
    assert client.get("/budget/summary", headers=headers).json()["spent"] == 70_000

    client.delete(f"/transactions/{tx_id}", headers=headers)
    assert client.get("/budget/summary", headers=headers).json()["spent"] == 0
