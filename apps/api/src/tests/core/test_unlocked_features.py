"""STTI Hub runs without the Enterprise Edition folder and has no license lock.

Features whose code ships here work; features whose code does not stay off, so
nobody is shown a screen with nothing behind it.
"""

from unittest.mock import patch

from httpx import ASGITransport, AsyncClient

from src.security.features_utils.resolve import resolve_feature


def test_messaging_is_available_without_the_enterprise_edition():
    with patch("src.security.features_utils.resolve.get_deployment_mode", return_value="oss"):
        messaging = resolve_feature("messaging", {}, 1)

    assert messaging["available"] is True
    assert messaging["enabled"] is True


def test_an_admin_can_still_switch_messaging_off():
    config = {"config_version": "2.0", "admin_toggles": {"messaging": {"org_disabled": True}}}

    with patch("src.security.features_utils.resolve.get_deployment_mode", return_value="oss"):
        messaging = resolve_feature("messaging", config, 1)

    assert messaging["enabled"] is False


def test_single_sign_on_stays_off_because_its_code_is_not_included():
    with patch("src.security.features_utils.resolve.get_deployment_mode", return_value="oss"):
        sso = resolve_feature("sso", {}, 1)

    assert sso["available"] is False


async def test_instance_info_carries_no_license_lock():
    from app import app

    with patch(
        "src.routers.instance.get_cached_instance_info",
        return_value={"default_org_slug": "default", "tenancy": "single"},
    ):
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            info = await client.get("/api/v1/instance/info")
            license_status = await client.get("/api/v1/instance/license")

    assert info.status_code == 200
    assert "license_locked" not in info.json()
    assert license_status.status_code == 404
