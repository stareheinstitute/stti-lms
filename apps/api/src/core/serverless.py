"""Whether the API runs as short-lived functions (Vercel) rather than as one
long-running server.

In serverless mode nothing may outlive a request: no loops or consumers start
at boot, and scheduled work arrives through ``POST /api/v1/internal/tick``.
"""

import os


def is_serverless() -> bool:
    """``STTIHUB_SERVERLESS``; off by default, so local development is unchanged."""
    return os.getenv("STTIHUB_SERVERLESS", "").strip().lower() in ("1", "true", "yes")
