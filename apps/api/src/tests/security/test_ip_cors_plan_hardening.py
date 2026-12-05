"""Regression tests: client-IP spoofing and the CSRF service-key skip."""

from datetime import datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch


from src.services.security.rate_limiting import get_client_ip

CATCH_ALL = r"\b((?:https?://)[^\s/$.?#].[^\s]*)\b"


# ---------------------------------------------------------------------------
# Client IP
# ---------------------------------------------------------------------------


def _ip_request(client_host, headers):
    return SimpleNamespace(
        client=SimpleNamespace(host=client_host) if client_host else None,
        headers=headers,
    )


class TestClientIp:
    def test_spoofed_leftmost_xff_ignored_behind_private_proxy(self, monkeypatch):
        monkeypatch.delenv("STTIHUB_SECURITY__TRUST_PROXY_HEADERS", raising=False)
        # Client sent "1.2.3.4"; the edge proxy appended the real peer.
        req = _ip_request(
            "10.0.0.5", {"X-Forwarded-For": "1.2.3.4, 8.8.4.4, 10.0.0.9"}
        )
        assert get_client_ip(req) == "8.8.4.4"

    def test_rotating_spoofed_values_share_one_key(self, monkeypatch):
        monkeypatch.delenv("STTIHUB_SECURITY__TRUST_PROXY_HEADERS", raising=False)
        ips = {
            get_client_ip(
                _ip_request("127.0.0.1", {"X-Forwarded-For": f"9.9.9.{i}, 1.1.1.1"})
            )
            for i in range(5)
        }
        assert ips == {"1.1.1.1"}

    def test_trust_switch_off_uses_direct_peer(self, monkeypatch):
        monkeypatch.setenv("STTIHUB_SECURITY__TRUST_PROXY_HEADERS", "false")
        req = _ip_request(
            "10.0.0.5", {"X-Forwarded-For": "8.8.4.4", "X-Real-IP": "8.8.4.5"}
        )
        assert get_client_ip(req) == "10.0.0.5"

    def test_untrusted_peer_ignores_headers(self, monkeypatch):
        monkeypatch.delenv("STTIHUB_SECURITY__TRUST_PROXY_HEADERS", raising=False)
        req = _ip_request("8.8.8.8", {"X-Forwarded-For": "1.2.3.4"})
        assert get_client_ip(req) == "8.8.8.8"


# ---------------------------------------------------------------------------
# CORS / CSRF catch-all regex
# ---------------------------------------------------------------------------


def _hosting(tenancy, allowed_regexp=CATCH_ALL, development_mode=False):
    return SimpleNamespace(
        hosting_config=SimpleNamespace(
            tenancy=tenancy,
            allowed_regexp=allowed_regexp,
            allowed_origins=[],
            frontend_domain="app.example.com",
            domain="example.com",
        ),
        general_config=SimpleNamespace(development_mode=development_mode),
    )


class TestCsrfServiceKeySkip:
    def _mw(self):
        from src.security.csrf import CSRFProtectionMiddleware

        with patch(
            "src.security.csrf.get_sttihub_config",
            return_value=_hosting("multi", allowed_regexp=""),
        ):
            return CSRFProtectionMiddleware(MagicMock())

    def _req(self, headers):
        req = MagicMock()
        req.headers = headers
        return req

    def test_internal_key_requires_valid_value(self, monkeypatch):
        monkeypatch.setenv("COLLAB_INTERNAL_KEY", "real-collab-key")
        monkeypatch.setenv("CLOUD_INTERNAL_KEY", "real-cloud-key")
        mw = self._mw()
        assert mw._is_csrf_exempt(self._req({"x-internal-key": "anything"})) is False
        assert mw._is_csrf_exempt(self._req({"x-internal-key": "real-collab-key"})) is True
        assert mw._is_csrf_exempt(self._req({"x-internal-key": "real-cloud-key"})) is True

    def test_unset_keys_never_exempt(self, monkeypatch):
        for name in ("COLLAB_INTERNAL_KEY", "CLOUD_INTERNAL_KEY", "STTIHUB_PLATFORM_API_KEY"):
            monkeypatch.delenv(name, raising=False)
        mw = self._mw()
        assert mw._is_csrf_exempt(self._req({"x-internal-key": ""})) is False
        assert mw._is_csrf_exempt(self._req({"x-platform-key": "x"})) is False

    def test_platform_key_requires_valid_value(self, monkeypatch):
        monkeypatch.setenv("STTIHUB_PLATFORM_API_KEY", "real-platform-key")
        mw = self._mw()
        assert mw._is_csrf_exempt(self._req({"x-platform-key": "guess"})) is False
        assert mw._is_csrf_exempt(self._req({"x-platform-key": "real-platform-key"})) is True


# ---------------------------------------------------------------------------
# Plan gates
# ---------------------------------------------------------------------------
