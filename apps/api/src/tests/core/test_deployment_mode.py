from src.core.deployment_mode import UNAVAILABLE_FEATURES


def test_features_without_code_stay_unavailable():
    assert {"sso", "scorm", "lti", "live_sessions", "payments", "newsletter"} <= UNAVAILABLE_FEATURES
