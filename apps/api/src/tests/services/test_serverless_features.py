"""What changes when the API runs as short-lived functions."""

import pytest
from fastapi import HTTPException
from starlette.requests import Request

from src.core.serverless import require_long_running_server
from src.services.security.rate_limiting import get_client_ip
from src.services.utils.hls_jobs import hls_enabled


def _request(headers: dict) -> Request:
    return Request({
        "type": "http",
        "headers": [(k.encode(), v.encode()) for k, v in headers.items()],
        "client": ("203.0.113.1", 1234),
    })


def test_rate_limit_uses_forwarded_client_address_on_vercel(monkeypatch):
    monkeypatch.setenv("VERCEL", "1")

    address = get_client_ip(_request({"x-vercel-forwarded-for": "198.51.100.7"}))

    assert address == "198.51.100.7"


def test_forged_address_header_is_ignored_elsewhere(monkeypatch):
    monkeypatch.delenv("VERCEL", raising=False)

    address = get_client_ip(_request({"x-vercel-forwarded-for": "198.51.100.7"}))

    assert address == "203.0.113.1"


def test_features_needing_a_long_running_server_are_off(monkeypatch):
    monkeypatch.setenv("STTIHUB_SERVERLESS", "true")
    monkeypatch.setenv("STTIHUB_HLS_ENABLED", "true")

    with pytest.raises(HTTPException) as refused:
        require_long_running_server()

    assert refused.value.status_code == 503
    assert hls_enabled() is False
