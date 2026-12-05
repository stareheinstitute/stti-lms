"""
Delivery feedback from the email provider.

Bounces and complaints have to reach us, or a dead address is mailed forever.
"""

import logging
import os

from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.events.database import get_db_session
from src.services.email.preferences import suppress_address

logger = logging.getLogger(__name__)


# --------------------------------------------------------------------------
# Delivery feedback
# --------------------------------------------------------------------------

# Resend signs webhooks with Svix, not a shared header we choose: the request
# carries svix-id / svix-timestamp / svix-signature and is verified against a
# `whsec_` signing secret. `resend.Webhooks.verify` does the HMAC-SHA256 check
# and also enforces a timestamp tolerance, so replays are rejected too.
#
# Only two events matter for reputation. A bounce whose type is "Permanent"
# means the address does not exist; "Temporary" is a full mailbox and the
# address is still good. A complaint means the recipient pressed the spam
# button, which is the single most expensive signal a sending domain can earn.
_SUPPRESSING_EVENTS = {
    "email.bounced": "bounce",
    "email.complained": "complaint",
    # Resend refused to send because the address is already on its own
    # suppression list; mirror that locally so we stop trying.
    "email.suppressed": "suppressed_by_provider",
}
_PERMANENT_BOUNCE_TYPES = {"permanent"}

internal_router = APIRouter()


def _verified_event(request: Request, raw_body: bytes) -> dict:
    """Verify a Resend webhook and return its parsed payload.

    Fails closed when the signing secret is unset: an unauthenticated endpoint
    that suppresses addresses would be a denial of service on your own mail.
    """
    from fastapi import HTTPException

    secret = (os.environ.get("STTIHUB_RESEND_WEBHOOK_SECRET") or "").strip()
    if not secret:
        logger.error("Delivery webhook received but no signing secret is configured")
        raise HTTPException(status_code=403, detail="Webhook verification unavailable")

    try:
        import resend

        return resend.Webhooks.verify(
            {
                # The exact bytes that were signed; re-serialising the parsed
                # JSON would change the payload and fail verification.
                "payload": raw_body.decode("utf-8"),
                "headers": {
                    "id": request.headers.get("svix-id", ""),
                    "timestamp": request.headers.get("svix-timestamp", ""),
                    "signature": request.headers.get("svix-signature", ""),
                },
                "webhook_secret": secret,
            }
        )
    except Exception as exc:
        # Covers a bad signature, a missing header, a stale timestamp and
        # unparseable JSON. None of them should say which.
        logger.warning("Rejected delivery webhook: %s", exc)
        raise HTTPException(status_code=403, detail="Invalid webhook signature")


@internal_router.post("/delivery-events")
async def delivery_events(
    request: Request,
    db_session: AsyncSession = Depends(get_db_session),
) -> dict:
    """Consume bounce and complaint callbacks from Resend.

    Without this a dead address is mailed forever and a spam complaint changes
    nothing, which is how a domain's reputation degrades once volume rises.
    """
    raw_body = await request.body()
    payload = _verified_event(request, raw_body)

    event_type = str(payload.get("type") or "")
    reason = _SUPPRESSING_EVENTS.get(event_type)
    if reason is None:
        return {"status": "ignored", "reason": "unhandled event"}

    data = payload.get("data") or {}

    if reason == "bounce":
        bounce_type = str((data.get("bounce") or {}).get("type") or "").lower()
        if bounce_type not in _PERMANENT_BOUNCE_TYPES:
            # Transient or undetermined: the mailbox was full or the receiving
            # server was unhappy today. Suppressing here would throw away good
            # addresses.
            return {"status": "ignored", "reason": f"non-permanent bounce ({bounce_type or "unknown"})"}

    recipients = data.get("to") or []
    if isinstance(recipients, str):
        recipients = [recipients]

    suppressed = 0
    for address in recipients:
        if await suppress_address(db_session, str(address).strip(), reason):
            suppressed += 1

    logger.info("Delivery feedback %s suppressed %s address(es)", reason, suppressed)
    return {"status": "ok", "reason": reason, "suppressed": suppressed}
