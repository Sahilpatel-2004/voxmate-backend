from __future__ import annotations

import hmac
import logging
from typing import Dict, Optional

from fastapi import Header, HTTPException, Request, status

from config.settings import get_settings

logger = logging.getLogger(__name__)


async def require_owner_auth(
    authorization: Optional[str] = Header(default=None),
) -> str:
    """Validate owner Bearer token against OWNER_API_SECRET using constant-time compare."""
    settings = get_settings()
    expected = settings.owner_api_secret.strip()
    if not expected:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="OWNER_API_SECRET is not configured on backend.",
        )

    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing or malformed Authorization Bearer header.",
        )

    token = authorization.split(" ", 1)[1].strip()
    if not token or not hmac.compare_digest(token, expected):
        logger.warning("Rejected unauthorized API access attempt.")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid owner API credentials.",
        )
    return "owner"


async def read_webhook_form(request: Request) -> Dict[str, str]:
    """Read URL-encoded form parameters from telephony provider webhooks."""
    form = await request.form()
    return {str(k): str(v) for k, v in form.items()}
