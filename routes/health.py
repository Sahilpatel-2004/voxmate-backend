from __future__ import annotations

from fastapi import APIRouter

from config.settings import get_settings
from services.greeting_service import GreetingService

router = APIRouter(tags=["Health"])


@router.get("/health")
async def health_check() -> dict:
    settings = get_settings()
    configured = bool(
        settings.telephony_account_id.strip()
        and settings.telephony_auth_token.strip()
        and settings.owner_api_secret.strip()
    )
    return {
        "status": "ok",
        "service": "voxmate-python-assistant",
        "provider": settings.telephony_provider,
        "configured": configured,
        "greetings_available": GreetingService.available_prerecorded_files(),
    }
