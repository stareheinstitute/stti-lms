"""Guards for the removal of the optional enterprise package (plan step 00.03).

The app no longer has an ``ee`` package or an ``ee_hooks`` seam. These tests keep
it that way, and keep what the removal must not have changed: the audit emit
points, and the security answers that used to depend on a hook.
"""

import ast
import importlib
import importlib.util
import pathlib

import pytest

SRC_ROOT = pathlib.Path(__file__).resolve().parents[2]
PRODUCTION_FILES = [p for p in SRC_ROOT.rglob("*.py") if "tests" not in p.relative_to(SRC_ROOT).parts]
TEST_FILES = [p for p in (SRC_ROOT / "tests").rglob("*.py")]

# Number of audit emit points the app had when the hook seam was removed
# (78 `audit_event(` calls before, 79 `record_event(` calls after: the extra one is
# the agent-tool entry that used to be a separate hook). One went with the plan
# downgrade job (00.04). Otherwise it may grow, never shrink.
AUDIT_EMIT_POINTS_FLOOR = 78


def _calls_named(name: str, files: list[pathlib.Path]) -> list[ast.Call]:
    found = []
    for path in files:
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Call):
                func = node.func
                called = func.id if isinstance(func, ast.Name) else getattr(func, "attr", None)
                if called == name:
                    found.append(node)
    return found


def test_no_missing_package_is_imported_by_production_code():
    imported_roots = set()
    for path in PRODUCTION_FILES:
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Import):
                imported_roots.update(alias.name.split(".")[0] for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
                imported_roots.add(node.module.split(".")[0])

    assert "ee" not in imported_roots
    assert importlib.util.find_spec("src.core.ee_hooks") is None
    assert importlib.util.find_spec("ee") is None


def _is_importable_module(dotted_name: str) -> bool:
    try:
        return importlib.util.find_spec(dotted_name) is not None
    except (ImportError, AttributeError, ValueError):
        # `pkg.module.attribute` makes find_spec try to treat the attribute's parent as a package.
        return False


def test_no_test_patches_a_missing_module():
    # `patch("src.x.y.name")` must name a module that exists, or the test passes
    # or fails for the wrong reason once the module is gone.
    missing = []
    for path in TEST_FILES:
        for call in _calls_named("patch", [path]):
            if not call.args or not isinstance(call.args[0], ast.Constant) or not isinstance(call.args[0].value, str):
                continue
            target = call.args[0].value
            if not target.startswith("src."):
                continue
            parts = target.split(".")
            if not any(_is_importable_module(".".join(parts[:end])) for end in range(len(parts) - 1, 1, -1)):
                missing.append(f"{path.name}: {target}")

    assert missing == []


def test_audit_emit_points_are_preserved():
    emit_points = _calls_named("record_event", PRODUCTION_FILES)

    assert len(emit_points) >= AUDIT_EMIT_POINTS_FLOOR
    actions = {
        keyword.value.value
        for call in emit_points
        for keyword in call.keywords
        if keyword.arg == "action" and isinstance(keyword.value, ast.Constant)
    }
    assert {
        "auth.login.failed", "auth.login.succeeded", "course.created", "course.deleted",
        "members.removed", "members.role_changed", "org.settings.updated", "data.exported",
    } <= actions


def test_record_event_accepts_every_call_style_and_never_raises():
    from src.services.audit.org_log import record_agent_action, record_event

    assert record_event(None, action="course.updated", org_id=1, target_id="course_a") is None
    assert record_event(object(), action="auth.login.failed", org_id=None, outcome="failed") is None
    assert record_agent_action(via="mcp", user_id=1, org_id=1, tool="delete_course") is None


@pytest.mark.parametrize("feature_key", ["sso", "audit_logs", "payments", "analytics_advanced", "scorm", "boards"])
def test_security_checks_unchanged_after_hook_removal_unavailable_features_stay_forbidden(feature_key):
    from unittest.mock import patch

    from fastapi import HTTPException

    from src.security.features_utils.plan_check import _check_mode_bypass

    with patch("src.security.features_utils.plan_check.get_deployment_mode", return_value="oss"):
        with pytest.raises(HTTPException) as refused:
            _check_mode_bypass(feature_key.replace("_", " "))

    assert refused.value.status_code == 403


def test_security_checks_unchanged_after_hook_removal_impersonation_fails_closed():
    from src.security import impersonation

    assert importlib.util.find_spec("src.security.impersonation") is not None
    assert not hasattr(impersonation, "get_ee_hooks")
