"""The organization audit log: the single entry point for recording what
happened (``record_event``) and helpers shared by core call sites.

Callers record an event after the action it describes has been committed.
The entry is written beside the request in a session of its own (see
``org_log_store``): a failing log never fails the action, and an action that
rolled back is never logged.
"""

from __future__ import annotations

from typing import Any, Optional

from src.services.audit import org_log_store
from src.services.audit.org_log_scrub import scrub

_OUTCOMES = ("success", "denied", "failed")


def _actor_of(actor: Any) -> tuple[Optional[int], Optional[str]]:
    """``(id, name)`` of whoever acted: a user object, a user id, or a label such as "system"."""
    if actor is None:
        return None, None
    if isinstance(actor, int) and not isinstance(actor, bool):
        return actor, None
    if isinstance(actor, str):
        return None, actor[:200]
    name = " ".join(p for p in (getattr(actor, "first_name", None), getattr(actor, "last_name", None)) if p).strip()
    return getattr(actor, "id", None), (name or getattr(actor, "username", None))


def _before_after(event: dict) -> tuple[Optional[dict], Optional[dict]]:
    """The before and after snapshots; ``changes={field: {from, to}}`` is the same thing written per field."""
    before, after = event.get("before"), event.get("after")
    changes = event.get("changes")
    if isinstance(changes, dict):
        before = {**(before or {}), **{k: v.get("from") for k, v in changes.items() if isinstance(v, dict)}}
        after = {**(after or {}), **{k: v.get("to") for k, v in changes.items() if isinstance(v, dict)}}
    return (scrub(before) if before else None), (scrub(after) if after else None)


def build_entry(*, action: str, org_id: Optional[int], **event: Any) -> dict:
    """The entry to store for one ``record_event`` call: secrets removed, sizes bounded."""
    actor_id, actor_label = _actor_of(event.get("actor") if event.get("actor") is not None else event.get("user_id"))
    before, after = _before_after(event)
    details = {**(event.get("details") or {}), **{k: event[k] for k in ("fields", "tool", "args", "title") if event.get(k) is not None}}
    outcome = event.get("outcome") if event.get("outcome") in _OUTCOMES else "success"
    target_id = event.get("target_id")
    target_type = event.get("target_type") or event.get("target_kind")
    return {
        "org_id": org_id, "action": str(action)[:80], "actor_id": actor_id, "actor_label": actor_label,
        "target_type": target_type and str(target_type)[:40],
        "target_id": None if target_id is None else str(target_id)[:120],
        "target_name": None if event.get("target_name") is None else str(event["target_name"])[:200],
        "outcome": outcome, "reason": None if event.get("reason") is None else str(event["reason"])[:300],
        "via": None if event.get("via") is None else str(event["via"])[:20],
        "before": before, "after": after, "details": scrub(details) if details else None,
        "member_orgs": bool(event.get("member_orgs")),
    }


def record_event(request: Any = None, *, action: str, org_id: Optional[int], **event: Any) -> None:
    """Record a typed entry in the organization's audit log: who did what to
    which target, with what outcome.

    ``action`` is a dotted verb (``course.updated``, ``auth.login.failed``).
    Accepted keywords: ``actor`` (user, user id or label), ``target_type``/
    ``target_id``/``target_name``, ``outcome`` (success, denied, failed),
    ``reason``, ``before``/``after`` (or ``changes={field: {from, to}}``),
    ``via``, ``fields``, ``details``, ``member_orgs``. Secret-looking fields are
    removed from every value.

    Fire-and-forget: it never raises and never waits; call it after committing.
    """
    try:
        org_log_store.write_in_background(build_entry(action=action, org_id=org_id, **event))
    except Exception:
        import logging

        logging.getLogger(__name__).exception("Could not start an audit entry for %s", action)


def record_agent_action(**event: Any) -> None:
    """Record one executed MCP tool call as ``agent.tool_called``. The typed events its
    services recorded stand beside it; the entry adds the app and the tool."""
    tool = event.get("tool") or "unknown"
    record_event(
        None, action="agent.tool_called", org_id=event.get("org_id"), actor=event.get("user_id"),
        target_type=event.get("target_kind"), target_id=event.get("target_id"), target_name=event.get("title") or tool,
        via=event.get("via"), details={**(event.get("details") or {}), "tool": tool, "args": event.get("args")},
    )


def audit_account_event(request: Any, action: str, user: Any, **event: Any) -> None:
    """An account-level event (2FA, password, email): filed under the org the
    session was signed in for, or, from the apex, under every org the user
    belongs to. The user is both actor and target unless given otherwise."""
    from src.security.session_context import held_org_id

    org_id: Optional[int] = event.pop("org_id", None) or held_org_id()
    event.setdefault("actor", user)
    event.setdefault("target_type", "user")
    event.setdefault("target_id", getattr(user, "user_uuid", None))
    event.setdefault("target_name", getattr(user, "username", None))
    record_event(request, action=action, org_id=org_id, member_orgs=True, **event)


def snapshot(obj: Any, fields: tuple[str, ...]) -> dict:
    """The named attributes of ``obj`` as a dict, for a before/after diff."""
    out = {}
    for f in fields:
        value = getattr(obj, f, None)
        if hasattr(value, "model_dump"):
            value = value.model_dump()
        elif isinstance(value, dict):
            value = dict(value)
        out[f] = value
    return out


async def user_label(db_session: Any, user_id: Optional[int]) -> tuple[Optional[str], Optional[str]]:
    """``(user_uuid, display name)`` of a user, for an entry's target."""
    if not user_id:
        return None, None
    try:
        from src.db.users import User

        user = await db_session.get(User, user_id)
    except Exception:
        return None, None
    if user is None:
        return None, None
    name = " ".join(p for p in (user.first_name, user.last_name) if p).strip()
    return user.user_uuid, (name or user.username)


async def role_name(db_session: Any, role_id: Optional[int]) -> Optional[str]:
    if not role_id:
        return None
    try:
        from src.db.roles import Role

        role = await db_session.get(Role, role_id)
    except Exception:
        return None
    return role.name if role else None


async def course_ref(db_session: Any, course_uuid: str) -> tuple[Optional[int], Optional[str]]:
    """``(org_id, name)`` of a course, for entries about it."""
    try:
        from sqlmodel import select

        from src.db.courses.courses import Course

        row = (await db_session.execute(
            select(Course.org_id, Course.name).where(Course.course_uuid == course_uuid)
        )).first()
    except Exception:
        return None, None
    return (row[0], row[1]) if row else (None, None)
