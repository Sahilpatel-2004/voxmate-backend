from __future__ import annotations

from typing import Dict, Literal
from pydantic import BaseModel


class AssistantConfigOut(BaseModel):
    owner_name: str
    assistant_name: str
    default_language: Literal["gu", "hi", "en"]
    requested_ring_timeout: int
    max_recording_seconds: int
    delete_remote_after_sync: bool
    telephony_provider: str
    greeting_text: str
    closing_message: str
    prerecorded_audio_available: Dict[str, bool]
