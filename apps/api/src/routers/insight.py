"""Dashboards and the audit log (phase 7)."""

from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlmodel.ext.asyncio.session import AsyncSession

from src.core.events.database import get_db_session
from src.security.auth import get_authenticated_user
from src.services.analytics import dashboards
from src.services.audit import org_log_store
from src.services.classes import access

router = APIRouter()


@router.get("/dashboards/classes/{class_uuid}", summary="One class at a glance (class staff)")
async def api_class_dashboard(class_uuid: str, user=Depends(get_authenticated_user), db: AsyncSession = Depends(get_db_session)):
    return await dashboards.class_dashboard(db, user.id, class_uuid)


@router.get("/dashboards/orgs/{org_id}", summary="The institute at a glance (administrators; teachers see their own classes)")
async def api_org_dashboard(org_id: int, user=Depends(get_authenticated_user), db: AsyncSession = Depends(get_db_session)):
    return await dashboards.org_dashboard(db, user.id, org_id)


@router.get("/audit/orgs/{org_id}", summary="The audit log (administrators)")
async def api_audit_entries(
    org_id: int, offset: int = Query(0, ge=0), limit: int = Query(org_log_store.PAGE_SIZE, ge=1, le=100),
    action: Optional[str] = Query(None, max_length=80), actor_id: Optional[int] = None, target_type: Optional[str] = Query(None, max_length=40),
    outcome: Optional[str] = Query(None, pattern="^(success|denied|failed)$"), since: Optional[datetime] = None, until: Optional[datetime] = None,
    search: Optional[str] = Query(None, max_length=100), user=Depends(get_authenticated_user), db: AsyncSession = Depends(get_db_session),
):
    await access.require_admin_of(db, user.id, org_id, "Only administrators can read the audit log")
    found = await org_log_store.page(
        db, org_id, offset=offset, limit=limit, action=action, actor_id=actor_id, target_type=target_type,
        outcome=outcome, since=since, until=until, search=search,
    )
    return {**found, "failed_writes": org_log_store.failed_write_count(org_id), "retention_days": org_log_store.RETENTION_DAYS}
