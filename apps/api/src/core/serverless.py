"""Whether the API runs as short-lived functions (Vercel) rather than as one
long-running server.

In serverless mode nothing may outlive a request: no loops or consumers start
at boot, and scheduled work arrives through ``POST /api/v1/internal/tick``.
"""

import os

from fastapi import HTTPException


def is_serverless() -> bool:
    """``STTIHUB_SERVERLESS``; off by default, so local development is unchanged."""
    return os.getenv("STTIHUB_SERVERLESS", "").strip().lower() in ("1", "true", "yes")


def require_long_running_server() -> None:
    """Route dependency for work that keeps files on one machine or runs on
    after the response, such as course imports."""
    if is_serverless():
        raise HTTPException(status_code=503, detail="This feature is not available on this site")
