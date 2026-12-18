from __future__ import annotations

from fastapi import APIRouter, Depends

from config.settings import get_settings
from models.assistant_model import AssistantConfigOut
from services.greeting_service import GreetingService
from services.security_service import require_owner_auth

router = APIRouter(
    prefix="/api/assistant",
    tags=["Assistant Config"],
    dependencies=[Depends(require_owner_auth)],
)


@router.get("/config", response_model=AssistantConfigOut)
async def get_assistant_config() -> AssistantConfigOut:
    settings = get_settings()
    return AssistantConfigOut(
        owner_name=settings.owner_name,
        assistant_name=settings.assistant_name,
        default_language=settings.default_language,
        requested_ring_timeout=settings.requested_ring_timeout,
        max_recording_seconds=settings.max_recording_seconds,
        delete_remote_after_sync=settings.delete_remote_after_sync,
        telephony_provider=settings.telephony_provider,
        greeting_text=GreetingService.get_greeting_text(),
        closing_message=GreetingService.get_closing_message(),
        prerecorded_audio_available=GreetingService.available_prerecorded_files(),
    )
