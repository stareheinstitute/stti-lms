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


@pytest.mark.parametrize(
    "module",
    [
        "src.security.features_utils.plans",
        "src.security.features_utils.plan_check",
        "src.services.orgs.usage",
        "src.services.orgs.plan_history",
        "src.services.security.account_age",
        "src.db.billing_usage",
        "src.db.organization_plan_history",
    ],
)
def test_plan_and_plan_limit_modules_are_gone(module):
    assert importlib.util.find_spec(module) is None


def test_no_route_reports_or_sells_capacity():
    paths = [getattr(route, "path", "") for route in v1_router.routes]

    assert [
        path for path in paths
        if path.endswith(("/{org_id}/usage", "/active-users", "/ai-credits/add", "/ai-credits/set"))
    ] == []


async def test_limits_still_enforced_where_needed(db, org):
    """With plan caps gone, AI use is capped only by the institute's own monthly
    setting; members and courses have no cap."""
    from datetime import datetime

    import src.db.ai_usage  # noqa: F401  (registers the ledger table)
    from src.db.ai_usage import AIUsageEvent
    from src.db.organization_config import OrganizationConfig
    from src.security.features_utils import ai_features
    from src.security.features_utils.usage import check_feature_enabled

    db.add(OrganizationConfig(
        org_id=org.id,
        config={"config_version": "2.0", "admin_toggles": {"ai": {"monthly_credit_cap": 10}}, "customization": {}},
        creation_date=str(datetime.now()), update_date=str(datetime.now()),
    ))
    db.add(AIUsageEvent(org_id=org.id, feature="magic_block", credits=9, charge_key="spent"))
    await db.commit()

    with pytest.raises(ai_features.AIFeatureOff) as refused:
        await ai_features.gate_metered_call("magic_block", org.id, db, amount=3)
    assert refused.value.code == ai_features.AI_MONTHLY_CAP_REACHED
    assert await check_feature_enabled("members", org.id, db) is True
    assert await check_feature_enabled("courses", org.id, db) is True


@pytest.mark.parametrize(
    "module",
    ["src.db.custom_domains", "src.routers.orgs.custom_domains", "src.services.orgs.custom_domains"],
)
def test_custom_domain_modules_are_gone(module):
    assert importlib.util.find_spec(module) is None


def test_the_backend_has_no_tenancy_or_hosting_mode():
    markers = ("get_deployment_mode", "STTIHUB_SAAS", "STTIHUB_TENANCY", "STTIHUB_COOKIE_DOMAIN")
    mentions = [
        path.name for path in PRODUCTION_FILES
        if any(marker in path.read_text(encoding="utf-8") for marker in markers)
    ]

    assert mentions == []


def test_no_route_manages_a_custom_domain():
    paths = [getattr(route, "path", "") for route in v1_router.routes]

    assert paths, "the router lists its routes"
    assert [path for path in paths if "domains" in path] == []


async def test_a_second_organization_cannot_be_created(db, org, mock_request, admin_user):
    from fastapi import HTTPException
    from sqlmodel import select

    from src.db.organizations import Organization, OrganizationCreate
    from src.services.orgs.orgs import create_org

    second = OrganizationCreate(name="Second Institute", slug="second", email="second@example.com")

    with pytest.raises(HTTPException) as refused:
        await create_org(mock_request, second, admin_user, db)

    assert refused.value.status_code == 403
    assert [row.slug for row in (await db.execute(select(Organization))).scalars()] == [org.slug]
