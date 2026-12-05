"""
Feature switches for services, and the count of AI credits an organization uses.

Nothing here limits how many members, courses or admins there may be. AI use is
counted in Redis; the only cap is the organization's own monthly credit cap
(``ai_features.gate_metered_call``) and the per-visitor ceiling on the demo.
"""

from datetime import datetime
from typing import Literal, Optional, TypeAlias

from fastapi import HTTPException
from sqlmodel import select
from sqlmodel.ext.asyncio.session import AsyncSession

from src.core.redis import get_redis_client as _get_redis_pool_client
from src.db.organization_config import OrganizationConfig
from src.db.roles import Role
from src.services.orgs.org_config_lookup import get_session_org_config

FeatureSet: TypeAlias = Literal["ai", "analytics", "members", "podcasts", "usergroups"]


def _get_redis_client():
    """Get a Redis client from the shared pool. Raises HTTP 500 if unavailable."""
    r = _get_redis_pool_client()
    if r is None:
        raise HTTPException(
            status_code=500,
            detail="Redis connection string not found",
        )
    return r


async def _get_org_config(org_id: int, db_session: AsyncSession) -> Optional[OrganizationConfig]:
    """Return OrganizationConfig with a Redis read-aside cache."""
    from src.services.orgs.cache import get_cached_org_config, set_cached_org_config

    raw = get_cached_org_config(org_id)
    if raw is not None:
        try:
            return OrganizationConfig(**raw)
        except Exception:
            pass

    stmt = select(OrganizationConfig).where(OrganizationConfig.org_id == org_id)
    org_config = (await db_session.execute(stmt)).scalar_one_or_none()

    if org_config is not None:
        try:
            set_cached_org_config(org_id, org_config.model_dump(mode="json"))
        except Exception:
            pass

    return org_config


async def check_feature_enabled(feature: FeatureSet, org_id: int, db_session: AsyncSession) -> bool:
    """True when ``feature`` is on for the org. Raises 404 when the org has no
    config and 403 when the feature is off."""
    from src.security.features_utils.resolve import resolve_feature

    org_config = await _get_org_config(org_id, db_session)
    if org_config is None:
        raise HTTPException(status_code=404, detail="Organization has no config")
    if not resolve_feature(feature, org_config.config or {})["enabled"]:
        raise HTTPException(
            status_code=403,
            detail=f"{feature.capitalize()} is not enabled for this organization",
        )
    return True


def _role_grants_dashboard_access(role: Optional[Role]) -> bool:
    """True if a role occupies an admin seat (dashboard.action_access == true).

    Mirrors the seat-counting logic in ``_get_actual_admin_seat_count`` so the
    gate and the count agree on what an "admin seat" is. Tolerates ``rights``
    being either a plain dict or a Pydantic model.
    """
    if role is None:
        return False
    rights = role.rights
    if rights is None:
        return False
    if not isinstance(rights, dict):
        try:
            rights = rights.model_dump()
        except Exception:
            return False
    return bool(rights.get("dashboard", {}).get("action_access", False))


# ============================================================================
# AI credit counting (Redis)
# ============================================================================

# The demo org is one shared organization whose credit pool every visitor
# draws from; without a per-visitor ceiling one visitor can drain it for all.
DEMO_AI_DAILY_REQUESTS_PER_USER = 20


_DEMO_AI_DAILY_KEY = "ai_demo_daily:{org_id}:{user_id}:{day}"


_DEMO_AI_DAILY_TTL_SECONDS = 2 * 24 * 3600


async def _enforce_demo_visitor_ai_cap(org_id: int, db_session: AsyncSession) -> None:
    """Cap each demo visitor at ``DEMO_AI_DAILY_REQUESTS_PER_USER`` AI requests/day.

    The acting user comes from ``enforce_ai_rate_limit``, which every AI route
    calls first. Calls without one (background jobs) fall through to the org
    pool. Raises 429 using the shared rate-limit envelope.
    """
    from datetime import timezone

    from src.services.demo.guards import is_demo_org
    from src.services.security.rate_limiting import ai_acting_user

    acting = ai_acting_user.get()
    if not acting or acting[1] != int(org_id):
        return
    if not await is_demo_org(org_id, db_session):
        return

    user_id = acting[0]
    r = _get_redis_client()
    day = datetime.now(timezone.utc).strftime("%Y%m%d")
    key = _DEMO_AI_DAILY_KEY.format(org_id=org_id, user_id=user_id, day=day)
    try:
        count = int(r.incr(key))
        if count == 1:
            r.expire(key, _DEMO_AI_DAILY_TTL_SECONDS)
    except Exception:
        # Fail closed, like the credit reservation itself.
        raise HTTPException(
            status_code=503,
            detail="AI credit store temporarily unavailable. Please retry.",
        )
    if count > DEMO_AI_DAILY_REQUESTS_PER_USER:
        raise HTTPException(
            status_code=429,
            detail={
                "code": "RATE_LIMITED",
                "message": (
                    f"The demo allows {DEMO_AI_DAILY_REQUESTS_PER_USER} AI requests "
                    "per visitor per day. Try again tomorrow."
                ),
            },
        )


async def _load_org_config_for_ai(org_id: int, db_session: AsyncSession):
    stmt = select(OrganizationConfig).where(OrganizationConfig.org_id == org_id)
    return (await db_session.execute(stmt)).scalars().first()


async def reserve_ai_credit(org_id: int, db_session: AsyncSession, amount: int = 1) -> int:
    """Count ``amount`` AI credits as used and return the new total.

    Raises 404 when the org has no config, 403 when AI is switched off, and the
    demo's per-visitor 429.
    """
    from src.security.features_utils.resolve import resolve_feature

    org_config = await _load_org_config_for_ai(org_id, db_session)
    if org_config is None:
        raise HTTPException(status_code=404, detail="Organization has no config")
    if not resolve_feature("ai", org_config.config or {})["enabled"]:
        raise HTTPException(status_code=403, detail="AI is not enabled for this organization")
    await _enforce_demo_visitor_ai_cap(org_id, db_session)
    return charge_ai_credits(org_id, amount)


def charge_ai_credits(org_id: int, amount: int) -> int:
    """Count ``amount`` more credits as used; returns the new total."""
    return int(_get_redis_client().incrby(f"ai_credits_used:{org_id}", amount))


_REFUND_LUA = """
local current = tonumber(redis.call("GET", KEYS[1]) or "0")
local decrement = tonumber(ARGV[1])
local new_val = current - decrement
if new_val < 0 then new_val = 0 end
redis.call("SET", KEYS[1], new_val)
return new_val
"""


def refund_ai_credit(org_id: int, amount: int = 1) -> int:
    """Take back ``amount`` reserved credits, so a failed model call is not
    counted. Clamped at zero, so a double refund cannot go negative."""
    if amount <= 0:
        return 0
    script = _get_redis_client().register_script(_REFUND_LUA)
    return int(script(keys=[f"ai_credits_used:{org_id}"], args=[str(int(amount))]))


def reset_ai_credits_usage(org_id: int) -> bool:
    """Start the count of used AI credits again from zero."""
    _get_redis_client().set(f"ai_credits_used:{org_id}", 0)
    return True


async def get_ai_credits_summary(org_id: int, db_session: AsyncSession) -> dict:
    """How many AI credits the org has used. There is no balance to run out."""
    if await get_session_org_config(db_session, org_id) is None:
        return {"error": "Organization has no config"}
    used = _get_redis_client().get(f"ai_credits_used:{org_id}")
    return {
        "base_credits": "unlimited",
        "total_credits": "unlimited",
        "used_credits": int(used) if used else 0,
        "remaining_credits": "unlimited",
    }
