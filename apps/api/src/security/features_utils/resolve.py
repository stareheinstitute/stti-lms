"""
Whether a feature is on for the organization.

A feature is off for one of two reasons: its code is not in this app
(``UNAVAILABLE_FEATURES``), or someone switched it off. There are no plans and
no count limits.
"""

from src.core.deployment_mode import UNAVAILABLE_FEATURES


# Features an org admin can turn on/off from its Features settings.
ORG_TOGGLEABLE_FEATURES = {
    "communities", "folders", "paths", "podcasts",
}


# Features that are always on (no admin toggle, cannot be disabled).
# User groups are not: they need the Standard plan (require_plan_for_usergroups
# on the /usergroups routers), and resolving them as always-on made the web
# offer them to Free orgs only for every call to come back 403.
ALWAYS_ON_FEATURES = {"courses", "assignments"}


# All known features
ALL_FEATURES = [
    "ai", "analytics", "api", "assignments", "audit_logs", "boards", "collaboration",
    "folders", "communities", "courses", "live_sessions",
    "lti", "members", "messaging", "paths", "payments", "playgrounds", "podcasts", "roles", "scorm",
    "sso", "usergroups", "versioning", "scim", "required_training", "company_seats", "newsletter",
    "crm", "crm_salesforce", "peer_review", "xapi",
]


def _get_admin_toggle(config: dict, feature: str) -> dict:
    """Get admin toggle for a feature, supporting both v1 and v2 formats."""
    version = config.get("config_version", "1.0")
    if version.startswith("2"):
        return config.get("admin_toggles", {}).get(feature, {})
    # v1: read from features section; map enabled=False → disabled=True
    v1_feature = config.get("features", {}).get(feature, {})
    toggle = {}
    if "enabled" in v1_feature:
        toggle["disabled"] = not v1_feature["enabled"]
    if "copilot_enabled" in v1_feature:
        toggle["copilot_enabled"] = v1_feature["copilot_enabled"]
    if "signup_mode" in v1_feature:
        toggle["signup_mode"] = v1_feature["signup_mode"]
    return toggle


def _state(enabled: bool, available: bool, disabled_by: str | None = None) -> dict:
    return {"enabled": enabled, "available": available, "disabled_by": disabled_by}


def _toggle_off_reason(admin_toggle: dict) -> str | None:
    """Who switched the feature off: the org itself, the platform, or nobody."""
    if admin_toggle.get("org_disabled", False):
        return "org"
    if admin_toggle.get("disabled", False):
        return "platform"
    return None


def resolve_feature(feature: str, config: dict) -> dict:
    """
    ``{"enabled", "available", "disabled_by"}`` for one feature.

    ``available``: the app has the feature. ``enabled``: it is also switched on.
    ``disabled_by``: why an available feature is off, "org" (its Features
    settings) or "platform" (the backoffice switch).
    """
    if feature in ALWAYS_ON_FEATURES:
        return _state(True, True)
    if feature in UNAVAILABLE_FEATURES:
        return _state(False, False)
    off_by = _toggle_off_reason(_get_admin_toggle(config, feature))
    return _state(off_by is None, True, off_by)


def resolve_all_features(config: dict) -> dict:
    """Every feature's state for an organization config."""
    return {feature: resolve_feature(feature, config) for feature in ALL_FEATURES}
