"""Reading and changing the rules at each scope.

A scope is addressed as (``"org"``, org id), (``"course"``, course uuid),
(``"path"``, path uuid) or (``"class"``, class uuid). Combining layers is left
to :mod:`src.services.rules.settings`.
"""

from datetime import datetime, timezone

from fastapi import HTTPException
from sqlmodel import select
from sqlmodel.ext.asyncio.session import AsyncSession

from src.db.classes import ClassEnrollment, TeachingClass
from src.db.organizations import Organization
from src.db.rules import RulesApplication, RuleSettings
from src.security.org_auth import is_org_admin, require_org_membership
from src.services.classes import access
from src.services.rules.settings import ADMIN_ONLY_GROUPS, GROUPS, SNAPSHOT_GROUPS, clean_layer, resolve_settings


async def _row(db: AsyncSession, scope: str, scope_id: int) -> RuleSettings | None:
    query = select(RuleSettings).where(RuleSettings.scope == scope, RuleSettings.scope_id == scope_id)
    return (await db.execute(query)).scalars().first()


async def _layer(db: AsyncSession, scope: str, scope_id: int) -> dict:
    row = await _row(db, scope, scope_id)
    return dict(row.values) if row else {}


async def _parent_layers(db: AsyncSession, klass: TeachingClass) -> list[dict]:
    kind, target_id = ("course", klass.course_id) if klass.course_id else ("path", klass.path_id)
    return [await _layer(db, "org", klass.org_id), await _layer(db, kind, target_id)]


async def effective_for_class(db: AsyncSession, klass: TeachingClass) -> dict:
    return resolve_settings([*await _parent_layers(db, klass), await _layer(db, "class", klass.id)])


async def snapshot_for_class(db: AsyncSession, klass: TeachingClass) -> dict:
    """The rules a student joining now is held to."""
    effective = await effective_for_class(db, klass)
    return {name: effective[name] for name in SNAPSHOT_GROUPS}


async def _locate(db: AsyncSession, user_id: int, scope: str, key: str) -> tuple[int, int, list[dict], bool]:
    """(org id, scope id, layers above, is admin), refusing people who do not
    teach at this scope."""
    if scope == "org":
        org = await db.get(Organization, int(key)) if key.isdigit() else None
        if org is None:
            raise HTTPException(status_code=404, detail="Organization not found")
        await access.require_admin_of(db, user_id, org.id, "Only administrators set the institute's rules")
        return org.id, org.id, [], True
    if scope == "class":
        klass = await access.require_class_staff(db, user_id, key)
        return klass.org_id, klass.id, await _parent_layers(db, klass), await is_org_admin(user_id, klass.org_id, db)
    if scope in ("course", "path"):
        target = await access.load_target(db, scope, key)
        await require_org_membership(user_id, target.org_id, db)
        if not await access.can_teach(db, user_id, target.org_id, key):
            raise HTTPException(status_code=403, detail=f"Only people who teach this {scope} can see its rules")
        above = [await _layer(db, "org", target.org_id)]
        return target.org_id, target.id, above, await is_org_admin(user_id, target.org_id, db)
    raise HTTPException(status_code=404, detail="Unknown scope")


async def get_rules(db: AsyncSession, user_id: int, scope: str, key: str) -> dict:
    """What this scope sets, what it would inherit, and the result."""
    _, scope_id, above, admin = await _locate(db, user_id, scope, key)
    own = await _layer(db, scope, scope_id)
    return {
        "own": own,
        "inherited": resolve_settings(above),
        "effective": resolve_settings([*above, own]),
        "editable_groups": [name for name in GROUPS if admin or name not in ADMIN_ONLY_GROUPS],
    }


async def save_group(db: AsyncSession, user_id: int, scope: str, key: str, group: str, values: dict) -> dict:
    """Replace what this scope sets for one group; ``{}`` inherits all of it."""
    org_id, scope_id, _, admin = await _locate(db, user_id, scope, key)
    if group in ADMIN_ONLY_GROUPS and not admin:
        raise HTTPException(status_code=403, detail="Only administrators can change these rules")
    try:
        cleaned = clean_layer({group: values})
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error))
    row = await _row(db, scope, scope_id) or RuleSettings(org_id=org_id, scope=scope, scope_id=scope_id)
    before = dict((row.values or {}).get(group) or {})
    merged = {name: stored for name, stored in (row.values or {}).items() if name != group}
    row.values = {**merged, **cleaned}
    row.updated_by = user_id
    row.updated_at = datetime.now(timezone.utc)
    db.add(row)
    await db.commit()
    from src.services.audit.org_log import record_event

    record_event(
        None, action="rules.updated", org_id=org_id, actor=user_id, target_type=f"{scope}_rules", target_id=key,
        before={group: before}, after={group: cleaned.get(group) or {}},
    )
    return await get_rules(db, user_id, scope, key)


async def apply_to_current_students(db: AsyncSession, user_id: int, class_uuid: str) -> int:
    """Hold current students to today's rules, and record who decided so."""
    klass = await access.require_class_staff(db, user_id, class_uuid)
    snapshot = await snapshot_for_class(db, klass)
    query = select(ClassEnrollment).where(ClassEnrollment.class_id == klass.id, ClassEnrollment.status == "active")
    enrollments = (await db.execute(query)).scalars().all()
    for enrollment in enrollments:
        enrollment.rules_snapshot = snapshot
        db.add(enrollment)
    db.add(RulesApplication(org_id=klass.org_id, class_id=klass.id, applied_by=user_id, students=len(enrollments)))
    await db.commit()
    return len(enrollments)
