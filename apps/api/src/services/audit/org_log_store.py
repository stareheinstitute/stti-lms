"""Where audit entries are kept: writing, reading, and pruning.

Writes go through a session of their own, opened after the action they record
has been committed, so a log entry can never describe an action that rolled
back, and a failing log can never roll back an action. A write that fails is
logged loudly and counted; ``failed_write_count`` is shown to administrators.

The count lives in Redis when it is configured and in the process otherwise, so
on serverless hosting without Redis it resets as instances do. That is the
known limit of counting a failure of the very store we would count it in.
"""

import asyncio
import logging
from datetime import datetime, timedelta, timezone
from typing import Optional

from sqlalchemy import delete, func, or_
from sqlmodel import col, select
from sqlmodel.ext.asyncio.session import AsyncSession

from src.db.audit_log import AuditLogEntry
from src.db.user_organizations import UserOrganization
from src.db.users import User

logger = logging.getLogger(__name__)

RETENTION_DAYS = 730  # two years
PURGE_BATCH = 5000
PAGE_SIZE = 50
_FAILURE_KEY = "audit:failed-writes:{org_id}"
_failures_in_process: dict[int, int] = {}
_pending: set[asyncio.Task] = set()


def _redis():
    from src.core.redis import get_redis_client

    return get_redis_client()


def _count_failure(org_ids: list[int]) -> None:
    for org_id in org_ids:
        _failures_in_process[org_id] = _failures_in_process.get(org_id, 0) + 1
        try:
            client = _redis()
            if client is not None:
                client.incr(_FAILURE_KEY.format(org_id=org_id))
        except Exception:
            logger.debug("Could not count an audit failure in Redis", exc_info=True)


def failed_write_count(org_id: int) -> int:
    """How many entries for this org could not be written (the larger of the shared and local counts)."""
    shared = 0
    try:
        client = _redis()
        if client is not None:
            shared = int(client.get(_FAILURE_KEY.format(org_id=org_id)) or 0)
    except Exception:
        logger.debug("Could not read the audit failure count from Redis", exc_info=True)
    return max(shared, _failures_in_process.get(org_id, 0))


async def _label_of(db: AsyncSession, actor_id: Optional[int], label: Optional[str]) -> str:
    if label:
        return label
    if actor_id is None:
        return "System"
    user = await db.get(User, actor_id)
    if user is None:
        return f"User {actor_id}"
    return " ".join(p for p in (user.first_name, user.last_name) if p).strip() or user.username


async def _orgs_of(db: AsyncSession, user_id: Optional[int]) -> list[int]:
    if user_id is None:
        return []
    return list((await db.execute(select(UserOrganization.org_id).where(UserOrganization.user_id == user_id))).scalars().all())


async def write(draft: dict) -> None:
    """Store one entry. ``draft`` holds the entry's fields plus ``actor_id``, an optional
    ``actor_label``, and ``member_orgs`` (file it under each org the actor belongs to).
    Never raises."""
    org_ids = [draft["org_id"]] if draft.get("org_id") else []
    try:
        from src.core.events.database import _async_session_factory

        async with _async_session_factory() as db:
            fields = {k: v for k, v in draft.items() if k not in ("member_orgs", "actor_label")}
            if draft.get("member_orgs") or not org_ids:
                org_ids = await _orgs_of(db, draft.get("actor_id")) or org_ids
            if not org_ids:
                return
            fields["actor_label"] = await _label_of(db, draft.get("actor_id"), draft.get("actor_label"))
            for org_id in org_ids:
                db.add(AuditLogEntry(**{**fields, "org_id": org_id}))
            await db.commit()
    except Exception:
        logger.error("Could not write audit entry %s; it is lost", draft.get("action"), exc_info=True)
        _count_failure(org_ids)


def write_in_background(draft: dict) -> None:
    """Start ``write`` beside the current request, finishing with it. Nothing happens without a running loop."""
    from src.core.background import finish_with_request

    try:
        task = asyncio.get_running_loop().create_task(write(draft))
    except RuntimeError:
        return
    _pending.add(task)
    task.add_done_callback(_pending.discard)
    finish_with_request(task)



def _filtered(org_id: int, *, action: Optional[str], actor_id: Optional[int], target_type: Optional[str],
              outcome: Optional[str], since: Optional[datetime], until: Optional[datetime], search: Optional[str]):
    conditions = [AuditLogEntry.org_id == org_id]
    if action:
        conditions.append(or_(AuditLogEntry.action == action, col(AuditLogEntry.action).startswith(action.rstrip(".") + ".")))
    if actor_id is not None:
        conditions.append(AuditLogEntry.actor_id == actor_id)
    if target_type:
        conditions.append(AuditLogEntry.target_type == target_type)
    if outcome:
        conditions.append(AuditLogEntry.outcome == outcome)
    if since:
        conditions.append(AuditLogEntry.created_at >= since)
    if until:
        conditions.append(AuditLogEntry.created_at < until)
    if search:
        like = f"%{search.strip()[:100]}%"
        conditions.append(or_(col(AuditLogEntry.actor_label).ilike(like), col(AuditLogEntry.target_name).ilike(like)))
    return conditions


def entry_view(entry: AuditLogEntry) -> dict:
    return {
        "id": entry.id, "at": entry.created_at, "actor_id": entry.actor_id, "actor": entry.actor_label,
        "action": entry.action, "target_type": entry.target_type, "target_id": entry.target_id,
        "target_name": entry.target_name, "outcome": entry.outcome, "reason": entry.reason, "via": entry.via,
        "before": entry.before, "after": entry.after, "details": entry.details,
    }


async def page(
    db: AsyncSession, org_id: int, *, offset: int = 0, limit: int = PAGE_SIZE, action: Optional[str] = None,
    actor_id: Optional[int] = None, target_type: Optional[str] = None, outcome: Optional[str] = None,
    since: Optional[datetime] = None, until: Optional[datetime] = None, search: Optional[str] = None,
) -> dict:
    """Newest entries first, with how many match the filters."""
    conditions = _filtered(org_id, action=action, actor_id=actor_id, target_type=target_type, outcome=outcome, since=since, until=until, search=search)
    total = (await db.execute(select(func.count(AuditLogEntry.id)).where(*conditions))).scalar_one()
    rows = (await db.execute(
        select(AuditLogEntry).where(*conditions).order_by(col(AuditLogEntry.created_at).desc(), col(AuditLogEntry.id).desc())
        .offset(max(0, offset)).limit(max(1, min(limit, 100)))
    )).scalars().all()
    return {"entries": [entry_view(e) for e in rows], "total": total}


async def purge_expired(db: AsyncSession, now: Optional[datetime] = None) -> int:
    """Delete up to one batch of entries older than the retention period; how many went."""
    cutoff = (now or datetime.now(timezone.utc)) - timedelta(days=RETENTION_DAYS)
    oldest = select(AuditLogEntry.id).where(AuditLogEntry.created_at < cutoff).order_by(AuditLogEntry.id).limit(PURGE_BATCH)
    result = await db.execute(delete(AuditLogEntry).where(col(AuditLogEntry.id).in_(oldest)))
    await db.commit()
    return result.rowcount or 0
