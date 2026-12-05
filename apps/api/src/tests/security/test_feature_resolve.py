"""A feature is on unless its code is not here or someone switched it off."""

from src.security.features_utils.resolve import (
    ALL_FEATURES,
    resolve_all_features,
    resolve_feature,
)


def test_a_feature_is_on_with_an_empty_config():
    assert resolve_feature("podcasts", {}) == {"enabled": True, "available": True, "disabled_by": None}


def test_the_organization_can_switch_a_feature_off():
    config = {"config_version": "2.0", "admin_toggles": {"podcasts": {"org_disabled": True}}}

    assert resolve_feature("podcasts", config) == {"enabled": False, "available": True, "disabled_by": "org"}


def test_the_platform_switch_turns_a_feature_off():
    config = {"config_version": "2.0", "admin_toggles": {"analytics": {"disabled": True}}}

    assert resolve_feature("analytics", config) == {"enabled": False, "available": True, "disabled_by": "platform"}


def test_a_version_one_config_switch_is_honoured():
    config = {"features": {"podcasts": {"enabled": False}}}

    assert resolve_feature("podcasts", config)["disabled_by"] == "platform"


def test_a_feature_without_code_is_unavailable_whatever_the_config_says():
    config = {"config_version": "2.0", "overrides": {"sso": {"force_enabled": True}}}

    assert resolve_feature("sso", config) == {"enabled": False, "available": False, "disabled_by": None}


def test_courses_cannot_be_switched_off():
    config = {"config_version": "2.0", "admin_toggles": {"courses": {"disabled": True}}}

    assert resolve_feature("courses", config)["enabled"] is True


def test_every_known_feature_is_resolved():
    assert list(resolve_all_features({})) == ALL_FEATURES
