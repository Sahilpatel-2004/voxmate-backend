from __future__ import annotations

from typing import List, Literal, Optional
from pydantic import BaseModel


class VoiceMessageOut(BaseModel):
    message_id: str
    provider_call_id: str
    provider_recording_id: str
    caller_number: Optional[str] = None
    caller_name: Optional[str] = None
    call_timestamp: Optional[str] = None
    call_duration_seconds: Optional[int] = None
    recording_duration_seconds: int
    audio_format: str
    recording_consent_status: Literal["granted", "declined", "unknown"] = "granted"
    recording_available: bool = True
    download_endpoint: str


class MessageListResponse(BaseModel):
    messages: List[VoiceMessageOut]
    total: int
    limit: int
    offset: int


class AckResponse(BaseModel):
    message_id: str
    provider_recording_id: str
    acknowledged: bool
    remote_deleted: bool
    detail: str
