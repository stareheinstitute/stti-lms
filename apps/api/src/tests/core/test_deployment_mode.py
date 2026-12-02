from types import SimpleNamespace
from unittest.mock import patch

from src.core.deployment_mode import UNAVAILABLE_FEATURES, get_deployment_mode, is_multi_org_allowed


def _config(saas_mode: bool):
    return SimpleNamespace(general_config=SimpleNamespace(saas_mode=saas_mode))


def test_saas_flag_selects_the_saas_mode():
    with patch("src.core.deployment_mode.get_sttihub_config", return_value=_config(True)):
        assert get_deployment_mode() == "saas"


def test_without_the_saas_flag_the_mode_is_oss():
    with patch("src.core.deployment_mode.get_sttihub_config", return_value=_config(False)):
        assert get_deployment_mode() == "oss"


def test_there_is_no_enterprise_mode_even_when_the_old_override_is_set(monkeypatch):
    monkeypatch.setenv("STTIHUB_FORCE_EE", "1")
    config = SimpleNamespace(general_config=SimpleNamespace(saas_mode=False, development_mode=True))
    with patch("src.core.deployment_mode.get_sttihub_config", return_value=config):
        assert get_deployment_mode() == "oss"


def test_only_saas_allows_more_than_one_organization():
    with patch("src.core.deployment_mode.get_sttihub_config", return_value=_config(False)):
        assert is_multi_org_allowed() is False
    with patch("src.core.deployment_mode.get_sttihub_config", return_value=_config(True)):
        assert is_multi_org_allowed() is True


def test_features_without_code_stay_unavailable():
    assert {"sso", "scorm", "lti", "live_sessions", "payments", "newsletter"} <= UNAVAILABLE_FEATURES
