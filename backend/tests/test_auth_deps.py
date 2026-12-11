import pytest
from fastapi import HTTPException

from app.api.deps import parse_device_id


def test_missing_header_is_401():
    for raw in (None, ""):
        with pytest.raises(HTTPException) as exc:
            parse_device_id(raw)
        assert exc.value.status_code == 401


@pytest.mark.parametrize("raw", ["short", "has space in it!!", "x" * 65, "ký-tự-lạ-123456"])
def test_malformed_device_id_is_400(raw):
    with pytest.raises(HTTPException) as exc:
        parse_device_id(raw)
    assert exc.value.status_code == 400


def test_valid_uuid_is_accepted_and_trimmed():
    value = "3f2b8c1e-5a4d-4e0b-9c7a-1d2e3f4a5b6c"
    assert parse_device_id(f"  {value} ") == value
