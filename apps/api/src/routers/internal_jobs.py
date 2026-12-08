"""The endpoint an outside scheduler calls to run due work.

It answers 404 to anyone without the secret, so the route looks absent to them.
"""

import hmac
import os
from typing import Optional

from fastapi import APIRouter, Depends, Header, HTTPException
from sqlmodel.ext.asyncio.session import AsyncSession

from src.core.events.database import get_db_session
from src.services.jobs.tick import run_due_jobs

router = APIRouter()


def _require_cron_secret(x_cron_secret: Optional[str] = Header(default=None)) -> None:
    expected = os.getenv("STTIHUB_CRON_SECRET", "")
    if not expected or not hmac.compare_digest((x_cron_secret or "").encode(), expected.encode()):
        raise HTTPException(status_code=404, detail="Not Found")


@router.post("/tick", dependencies=[Depends(_require_cron_secret)], include_in_schema=False)
async def tick(db_session: AsyncSession = Depends(get_db_session)) -> dict:
    report = await run_due_jobs(db_session)
    return {"ran": report.ran, "failed": report.failed}
