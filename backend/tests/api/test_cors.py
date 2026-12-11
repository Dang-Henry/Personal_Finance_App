"""CORS chỉ bật khi cấu hình CORS_ORIGIN_REGEX (dev: Flutter web ở localhost).

Mặc định (production) không có CORS: app mobile gọi API trực tiếp, không qua trình duyệt.
"""

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app

DEV_REGEX = r"^http://(localhost|127\.0\.0\.1)(:\d+)?$"


def preflight(client, origin):
    return client.options(
        "/budget/summary",
        headers={
            "Origin": origin,
            "Access-Control-Request-Method": "GET",
            "Access-Control-Request-Headers": "x-device-id",
        },
    )


def test_app_without_cors_setting_rejects_browser_origins():
    # Dựng app tường minh, không đọc backend/.env của máy dev.
    resp = preflight(TestClient(create_app(cors_origin_regex=None)), "http://localhost:3000")
    assert "access-control-allow-origin" not in resp.headers


def test_cors_is_off_by_default_in_code():
    # Giá trị mặc định trong code (khi .env không đặt gì) là tắt CORS.
    assert Settings.model_fields["cors_origin_regex"].default is None


@pytest.mark.parametrize(
    "origin", ["http://localhost:5173", "http://127.0.0.1:61234", "http://localhost"]
)
def test_dev_regex_allows_localhost(origin):
    resp = preflight(TestClient(create_app(cors_origin_regex=DEV_REGEX)), origin)
    assert resp.status_code == 200
    assert resp.headers["access-control-allow-origin"] == origin
    assert "x-device-id" in resp.headers["access-control-allow-headers"].lower()


@pytest.mark.parametrize("origin", ["https://evil.example", "http://localhost.evil.example"])
def test_dev_regex_rejects_other_origins(origin):
    resp = preflight(TestClient(create_app(cors_origin_regex=DEV_REGEX)), origin)
    assert "access-control-allow-origin" not in resp.headers
