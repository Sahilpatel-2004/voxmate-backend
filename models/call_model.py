from __future__ import annotations

from typing import Optional
from pydantic import BaseModel


class IncomingCallEvent(BaseModel):
    provider_call_id: str
    caller_number: Optional[str] = None
    called_number: Optional[str] = None
    forwarded_from: Optional[str] = None
    call_status: str = "ringing"
    timestamp: Optional[str] = None


class ProviderCallSummary(BaseModel):
    provider_call_id: str
    caller_number: Optional[str] = None
    caller_name: Optional[str] = None
    call_timestamp: Optional[str] = None
    call_duration_seconds: Optional[int] = None
    status: str = "completed"
