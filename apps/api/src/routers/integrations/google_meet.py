"""Connecting the Google account that makes Meet links (administrators only)."""

from fastapi import APIRouter, Depends, Request
from fastapi.responses import RedirectResponse
from sqlmodel.ext.asyncio.session import AsyncSession

from src.core.events.database import get_db_session
from src.security.auth import get_authenticated_user
from src.services.classes import access
from src.services.email.utils import _configured_frontend_base_url
from src.services.meetings import google_oauth

router = APIRouter()
# Google's browser redirect carries no sign-in; the signed state identifies the administrator.
callback_router = APIRouter()

CALLBACK_PATH = "/api/v1/integrations/google_meet/callback"


def _base(request: Request) -> str:
    return _configured_frontend_base_url() or str(request.base_url).rstrip("/")


@router.get("/status", summary="Whether Google Meet is set up and connected")
async def api_status(org_id: int, user=Depends(get_authenticated_user), db: AsyncSession = Depends(get_db_session)):
    await access.require_admin_of(db, user.id, org_id)
    return await google_oauth.status_of(db, org_id)


@router.get("/connect", summary="The Google page where an administrator connects the organiser account")
async def api_connect(org_id: int, request: Request, user=Depends(get_authenticated_user), db: AsyncSession = Depends(get_db_session)):
    await access.require_admin_of(db, user.id, org_id)
    return {"url": google_oauth.authorization_url(org_id, user.id, _base(request) + CALLBACK_PATH)}


@router.delete("/", summary="Disconnect the Google account")
async def api_disconnect(org_id: int, user=Depends(get_authenticated_user), db: AsyncSession = Depends(get_db_session)):
    await access.require_admin_of(db, user.id, org_id)
    await google_oauth.disconnect(db, org_id)
    return {"ok": True}


@callback_router.get("/callback", include_in_schema=False)
async def api_callback(code: str, state: str, request: Request, db: AsyncSession = Depends(get_db_session)):
    await google_oauth.complete_connection(db, code, state, _base(request) + CALLBACK_PATH)
    return RedirectResponse(_base(request) + "/dash/classes/rules?google=connected")
