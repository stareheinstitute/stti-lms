"""Connecting the Google account that owns the institute's Meet events.

An administrator starts the flow from the dashboard; Google sends the browser
back to the callback with a code. The ``state`` value ties the callback to the
administrator and institute that started it, and expires after ten minutes, so
the callback needs no sign-in of its own.
"""

import base64
import hashlib
import hmac
import json
import time
from datetime import datetime, timezone
from typing import Optional
from urllib.parse import urlencode

from fastapi import HTTPException
from sqlmodel import select
from sqlmodel.ext.asyncio.session import AsyncSession

from config.config import get_sttihub_config
from src.db.integration_credentials import IntegrationCredential
from src.services.meetings import service
from src.services.meetings.google_meet import AUTH_URL, SCOPE, TOKEN_URL
from src.services.webhooks.crypto import encrypt_secret

STATE_LIFETIME_SECONDS = 600
GOOGLE_SCOPES = f"openid email {SCOPE}"


def _sign(body: str) -> str:
    key = get_sttihub_config().security_config.auth_jwt_secret_key.encode()
    return hmac.new(key, body.encode(), hashlib.sha256).hexdigest()


def make_state(org_id: int, user_id: int, now: Optional[float] = None) -> str:
    body = f"{org_id}.{user_id}.{int((now or time.time()) + STATE_LIFETIME_SECONDS)}"
    return f"{body}.{_sign(body)}"


def read_state(state: str, now: Optional[float] = None) -> tuple[int, int]:
    """(org id, user id) of a state this app made and that has not expired."""
    try:
        org_id, user_id, expires, signature = state.split(".")
        valid = hmac.compare_digest(signature, _sign(f"{org_id}.{user_id}.{expires}")) and int(expires) >= (now or time.time())
    except ValueError:
        valid = False
    if not valid:
        raise HTTPException(status_code=400, detail="This connection link has expired. Start again from the dashboard.")
    return int(org_id), int(user_id)


def authorization_url(org_id: int, user_id: int, redirect_uri: str) -> str:
    settings = service.google_oauth_settings()
    if settings is None:
        raise HTTPException(status_code=409, detail="Google Meet is not set up on this server")
    query = urlencode({
        "client_id": settings[0], "redirect_uri": redirect_uri, "response_type": "code", "scope": GOOGLE_SCOPES,
        # offline + consent: without both Google may not return a refresh token.
        "access_type": "offline", "prompt": "consent", "state": make_state(org_id, user_id),
    })
    return f"{AUTH_URL}?{query}"


def _email_of(id_token: Optional[str]) -> Optional[str]:
    """The email in an id token Google just handed us over TLS (no signature check needed)."""
    try:
        payload = id_token.split(".")[1]
        return json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4))).get("email")
    except Exception:
        return None


async def complete_connection(db: AsyncSession, code: str, state: str, redirect_uri: str) -> IntegrationCredential:
    """Exchange the code for a refresh token and store it, encrypted."""
    org_id, user_id = read_state(state)
    settings = service.google_oauth_settings()
    if settings is None:
        raise HTTPException(status_code=409, detail="Google Meet is not set up on this server")
    async with service.new_http_client() as client:
        response = await client.post(TOKEN_URL, data={
            "code": code, "client_id": settings[0], "client_secret": settings[1],
            "redirect_uri": redirect_uri, "grant_type": "authorization_code",
        })
    body = response.json() if response.content else {}
    if response.status_code != 200 or not body.get("refresh_token"):
        raise HTTPException(status_code=400, detail="Google did not give access. Try connecting again and accept every permission.")
    credential = (await db.execute(
        select(IntegrationCredential).where(
            IntegrationCredential.org_id == org_id, IntegrationCredential.provider == service.GOOGLE_CREDENTIAL
        )
    )).scalars().first() or IntegrationCredential(org_id=org_id, provider=service.GOOGLE_CREDENTIAL, encrypted_token="")
    credential.encrypted_token = encrypt_secret(body["refresh_token"])
    credential.account_email = _email_of(body.get("id_token"))
    credential.status, credential.connected_by = "connected", user_id
    credential.updated_at = datetime.now(timezone.utc)
    db.add(credential)
    await db.commit()
    return credential


async def status_of(db: AsyncSession, org_id: int) -> dict:
    credential = (await db.execute(
        select(IntegrationCredential).where(
            IntegrationCredential.org_id == org_id, IntegrationCredential.provider == service.GOOGLE_CREDENTIAL
        )
    )).scalars().first()
    return {
        "configured": service.google_oauth_settings() is not None,
        "connected": credential is not None and credential.status == "connected",
        "account_email": credential.account_email if credential else None,
    }


async def disconnect(db: AsyncSession, org_id: int) -> None:
    credential = (await db.execute(
        select(IntegrationCredential).where(
            IntegrationCredential.org_id == org_id, IntegrationCredential.provider == service.GOOGLE_CREDENTIAL
        )
    )).scalars().first()
    if credential is not None:
        await db.delete(credential)
        await db.commit()
