from __future__ import annotations

from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import StreamingResponse
import httpx

from models.message_model import AckResponse, MessageListResponse, VoiceMessageOut
from services.message_service import message_service
from services.security_service import require_owner_auth
from services.telephony_provider import TelephonyProvider, get_telephony_provider

router = APIRouter(
    prefix="/api/messages",
    tags=["Voice Messages"],
    dependencies=[Depends(require_owner_auth)],
)


@router.get("", response_model=MessageListResponse)
async def list_messages(
    limit: int = Query(default=25, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    since: Optional[str] = Query(default=None),
    provider: TelephonyProvider = Depends(get_telephony_provider),
) -> MessageListResponse:
    try:
        return await message_service.list_messages(
            provider=provider,
            limit=limit,
            offset=offset,
            since=since,
        )
    except RuntimeError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc
    except httpx.HTTPError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Telephony provider error: {exc}",
        ) from exc


@router.get("/{message_id}", response_model=VoiceMessageOut)
async def get_message(
    message_id: str,
    provider: TelephonyProvider = Depends(get_telephony_provider),
) -> VoiceMessageOut:
    try:
        msg = await message_service.get_message(provider=provider, message_id=message_id)
    except RuntimeError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc
    except httpx.HTTPError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Telephony provider error: {exc}",
        ) from exc

    if msg is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Message not found")
    return msg


@router.get("/{message_id}/audio")
async def download_message_audio(
    message_id: str,
    provider: TelephonyProvider = Depends(get_telephony_provider),
) -> StreamingResponse:
    try:
        content_type, byte_stream = await message_service.stream_audio(
            provider=provider,
            message_id=message_id,
        )
    except FileNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except RuntimeError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc
    except httpx.HTTPError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Provider download stream error: {exc}",
        ) from exc

    ext = "wav" if content_type == "audio/wav" else "mp3"
    return StreamingResponse(
        byte_stream,
        media_type=content_type,
        headers={
            "Content-Disposition": f'attachment; filename="{message_id}.{ext}"',
            "Cache-Control": "no-store",
        },
    )


@router.post("/{message_id}/ack", response_model=AckResponse)
async def acknowledge_message(
    message_id: str,
    provider: TelephonyProvider = Depends(get_telephony_provider),
) -> AckResponse:
    try:
        return await message_service.acknowledge_message(
            provider=provider,
            message_id=message_id,
        )
    except httpx.HTTPError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Provider deletion failed: {exc}",
        ) from exc
