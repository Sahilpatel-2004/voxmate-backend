from __future__ import annotations

import logging
from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.responses import FileResponse

from config.settings import get_settings
from services.greeting_service import GreetingService
from services.recording_service import recording_service
from services.security_service import read_webhook_form
from services.telephony_provider import TelephonyProvider, get_telephony_provider

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/telephony", tags=["Telephony Webhooks"])


@router.get("/greetings/{filename}")
async def serve_greeting_audio(filename: str):
    settings = get_settings()
    if filename not in {"gujarati.mp3", "hindi.mp3", "english.mp3"}:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found")
    path = (settings.greetings_dir / filename).resolve()
    if not str(path).startswith(str(settings.greetings_dir.resolve())) or not path.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Greeting audio file not supplied yet.",
        )
    return FileResponse(path=str(path), media_type="audio/mpeg", filename=filename)


@router.post("/incoming")
async def telephony_incoming_webhook(
    request: Request,
    provider: TelephonyProvider = Depends(get_telephony_provider),
) -> Response:
    form_data = await read_webhook_form(request)
    if not provider.validate_webhook(request, form_data):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Invalid telephony webhook signature.",
        )

    settings = get_settings()
    call_id = form_data.get("CallSid") or form_data.get("Sid") or ""
    caller = form_data.get("From") or "unknown"
    logger.info("Incoming forwarded call validated: call_id=%s caller_present=%s", call_id, caller != "unknown")

    base = settings.public_base_url.strip().rstrip("/")
    consent_url = f"{base}/telephony/consent" if base else "/telephony/consent"
    instruction = provider.build_greeting_and_consent_response(
        consent_action_url=consent_url,
        language=settings.default_language,
    )
    return Response(content=instruction.content, media_type=instruction.media_type)


@router.post("/consent")
async def telephony_consent_webhook(
    request: Request,
    provider: TelephonyProvider = Depends(get_telephony_provider),
) -> Response:
    form_data = await read_webhook_form(request)
    if not provider.validate_webhook(request, form_data):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Invalid telephony webhook signature.",
        )

    settings = get_settings()
    digits = (form_data.get("Digits") or "").strip()

    if digits == "1":
        base = settings.public_base_url.strip().rstrip("/")
        rec_url = f"{base}/telephony/recording" if base else "/telephony/recording"
        instruction = provider.build_start_recording_response(
            recording_action_url=rec_url,
            max_seconds=settings.max_recording_seconds,
            language=settings.default_language,
        )
        return Response(content=instruction.content, media_type=instruction.media_type)

    reason = "declined" if digits == "2" else "timeout_or_invalid"
    instruction = provider.build_decline_or_timeout_response(
        reason=reason,
        language=settings.default_language,
    )
    return Response(content=instruction.content, media_type=instruction.media_type)


@router.post("/recording")
async def telephony_recording_webhook(
    request: Request,
    provider: TelephonyProvider = Depends(get_telephony_provider),
) -> Response:
    form_data = await read_webhook_form(request)
    if not provider.validate_webhook(request, form_data):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Invalid telephony webhook signature.",
        )

    settings = get_settings()
    rec_id = form_data.get("RecordingSid") or ""
    rec_url = form_data.get("RecordingUrl")
    rec_status = form_data.get("RecordingStatus") or "completed"
    try:
        duration = int(form_data.get("RecordingDuration") or 0)
    except ValueError:
        duration = 0

    if rec_id and recording_service.is_duplicate_event(rec_id):
        logger.info("Ignored duplicate recording webhook event for %s", rec_id)
    elif not recording_service.is_valid_recording(
        recording_id=rec_id,
        recording_url=rec_url,
        duration_seconds=duration,
        status=rec_status,
    ):
        logger.info(
            "Skipped invalid/empty recording event: sid=%s status=%s dur=%s",
            rec_id,
            rec_status,
            duration,
        )
    else:
        logger.info("Validated completed recording %s (%ss)", rec_id, duration)

    instruction = provider.build_recording_complete_response(
        language=settings.default_language,
    )
    return Response(content=instruction.content, media_type=instruction.media_type)
