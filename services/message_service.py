from __future__ import annotations

from typing import AsyncIterator, List, Optional, Set

from config.settings import get_settings
from models.message_model import AckResponse, MessageListResponse, VoiceMessageOut
from services.telephony_provider import ProviderRecording, TelephonyProvider


class MessageService:
    """Retrieves pending voice messages directly from the telephony provider API
    (no permanent backend database) and handles idempotent acknowledgement/deletion."""

    def __init__(self) -> None:
        self._acked_ids_this_process: Set[str] = set()

    def _to_out(self, rec: ProviderRecording) -> VoiceMessageOut:
        return VoiceMessageOut(
            message_id=rec.provider_recording_id,
            provider_call_id=rec.provider_call_id,
            provider_recording_id=rec.provider_recording_id,
            caller_number=rec.caller_number,
            caller_name=rec.caller_name,
            call_timestamp=rec.call_timestamp,
            call_duration_seconds=rec.call_duration_seconds,
            recording_duration_seconds=rec.recording_duration_seconds,
            audio_format=rec.audio_format,
            recording_consent_status="granted",
            recording_available=True,
            download_endpoint=f"/api/messages/{rec.provider_recording_id}/audio",
        )

    async def list_messages(
        self,
        provider: TelephonyProvider,
        limit: int = 25,
        offset: int = 0,
        since: Optional[str] = None,
    ) -> MessageListResponse:
        raw_recordings = await provider.list_recordings(
            limit=limit,
            offset=offset,
            since=since,
        )
        filtered = [
            self._to_out(rec)
            for rec in raw_recordings
            if rec.provider_recording_id not in self._acked_ids_this_process
        ]
        return MessageListResponse(
            messages=filtered,
            total=len(filtered),
            limit=limit,
            offset=offset,
        )

    async def get_message(
        self,
        provider: TelephonyProvider,
        message_id: str,
    ) -> Optional[VoiceMessageOut]:
        rec = await provider.get_recording(message_id)
        if rec is None or rec.recording_duration_seconds < 2:
            return None
        return self._to_out(rec)

    async def stream_audio(
        self,
        provider: TelephonyProvider,
        message_id: str,
    ) -> tuple[str, AsyncIterator[bytes]]:
        rec = await provider.get_recording(message_id)
        if rec is None:
            raise FileNotFoundError(f"Recording {message_id} not found at provider.")
        content_type = "audio/wav" if rec.audio_format.lower() == "wav" else "audio/mpeg"
        return content_type, provider.stream_recording_audio(rec)

    async def acknowledge_message(
        self,
        provider: TelephonyProvider,
        message_id: str,
    ) -> AckResponse:
        settings = get_settings()
        self._acked_ids_this_process.add(message_id)

        remote_deleted = False
        if settings.delete_remote_after_sync:
            remote_deleted = await provider.delete_recording(message_id)

        return AckResponse(
            message_id=message_id,
            provider_recording_id=message_id,
            acknowledged=True,
            remote_deleted=remote_deleted,
            detail=(
                "Acknowledged and deleted from provider."
                if remote_deleted
                else "Acknowledged locally; provider recording retained per policy."
            ),
        )


message_service = MessageService()
