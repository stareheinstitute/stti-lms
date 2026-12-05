"""Guards for the removal of sales features (plan step 00.04). Grows with each
feature removed."""

import importlib.util
import pathlib

import pytest

from src.router import v1_router

SRC_ROOT = pathlib.Path(__file__).resolve().parents[2]
PRODUCTION_FILES = [p for p in SRC_ROOT.rglob("*.py") if "tests" not in p.relative_to(SRC_ROOT).parts]


def test_the_marketing_sync_is_gone_from_the_backend():
    mentions = [
        path.name for path in PRODUCTION_FILES
        if any(marker in path.read_text(encoding="utf-8") for marker in ("services.marketing", "LOOPS_API_KEY", "loops.so"))
    ]

    assert mentions == []
    assert importlib.util.find_spec("src.services.marketing") is None


def test_app_imports_without_removed_models():
    import app

    assert not [route.path for route in app.app.routes if "loops" in getattr(route, "path", "")]


@pytest.mark.parametrize(
    "module",
    [
        "src.services.plans",
        "src.services.packs",
        "src.routers.plans",
        "src.routers.orgs.org_plan",
        "src.routers.orgs.packs",
        "src.routers.orgs.plan_overview",
        "src.db.org_plan_state",
        "src.db.packs",
    ],
)
def test_trial_plan_and_pack_modules_are_gone(module):
    assert importlib.util.find_spec(module) is None


def test_no_route_sells_or_reports_a_plan():
    paths = [getattr(route, "path", "") for route in v1_router.routes]

    sales = [
        path
        for path in paths
        if any(part in path for part in ("/packs", "/plan-overview", "/trial", "/cloud_internal", "/onboarding/hub"))
        or path.endswith("/plans")
    ]

    assert paths, "the router lists its routes"
    assert sales == []


@pytest.mark.parametrize("module", ["src.services.nudges", "src.services.email.nudge_translations", "src.db.nudges"])
def test_the_lifecycle_sales_emails_are_gone(module):
    assert importlib.util.find_spec(module) is None
