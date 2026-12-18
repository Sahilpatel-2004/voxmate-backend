from __future__ import annotations

import os
import sys
from typing import AsyncIterator, Dict, List, Optional

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from fastapi import Request
from fastapi.testclient import TestClient
import httpx
import pytest

os.environ["OWNER_API_SECRET"] = "test-owner-secret-123"
os.environ["TELEPHONY_PROVIDER"] = "twilio"
os.environ["TELEPHONY_ACCOUNT_ID"] = "AC_TEST_123"
os.environ["TELEPHONY_AUTH_TOKEN"] = "test_auth_token"
os.environ["DEFAULT_LANGUAGE"] = "gu"
os.environ["DELETE_REMOTE_AFTER_SYNC"] = "false"

from config.settings import get_settings  # noqa: E402
from main import app  # noqa: E402
from models.call_model import ProviderCallSummary  # noqa: E402
from services.message_service import message_service  # noqa: E402
from services.recording_service import recording_service  # noqa: E402
from services.telephony_provider import (  # noqa: E402
    ProviderInstruction,
    ProviderRecording,
    TelephonyProvider,
    get_telephony_provider,
)


class FakeTelephonyProvider(TelephonyProvider):
    def __init__(self) -> None:
        self.reject_signature = False
        self.raise_http_error = False
        self.deleted_ids: List[str] = []
        self.recordings: List[ProviderRecording] = [
            ProviderRecording(
                provider_recording_id="RE001",
                provider_call_id="CA001",
                caller_number="+919876543210",
                caller_name=None,
                call_timestamp="2026-12-17T14:30:00Z",
                call_duration_seconds=25,
                recording_duration_seconds=18,
                audio_format="mp3",
                media_url="https://api.twilio.com/fake/RE001.mp3",
            ),
            ProviderRecording(
                provider_recording_id="RE002",
                provider_call_id="CA002",
                caller_number=None,  # unavailable caller number
                caller_name=None,
                call_timestamp="2026-12-17T14:35:00Z",
                call_duration_seconds=None,
                recording_duration_seconds=12,
                audio_format="mp3",
                media_url="https://api.twilio.com/fake/RE002.mp3",
            ),
        ]

    def validate_webhook(self, request: Request, form_data: Dict[str, str]) -> bool:
        return not self.reject_signature

    def build_greeting_and_consent_response(
        self, consent_action_url: str, language: str
    ) -> ProviderInstruction:
        return ProviderInstruction(
            content=(
                f'<Response><Gather numDigits="1" action="{consent_action_url}">'
                f"<Say>Greeting ({language})</Say></Gather></Response>"
            )
        )

    def build_start_recording_response(
        self, recording_action_url: str, max_seconds: int, language: str
    ) -> ProviderInstruction:
        return ProviderInstruction(
            content=(
                f'<Response><Record maxLength="{max_seconds}" playBeep="true" '
                f'action="{recording_action_url}"/></Response>'
            )
        )

    def build_decline_or_timeout_response(
        self, reason: str, language: str
    ) -> ProviderInstruction:
        return ProviderInstruction(
            content=f"<Response><Say>Declined: {reason}</Say><Hangup/></Response>"
        )

    def build_recording_complete_response(self, language: str) -> ProviderInstruction:
        return ProviderInstruction(
            content="<Response><Say>Thank you. Your message has been recorded.</Say><Hangup/></Response>"
        )

    async def list_recordings(
        self, limit: int = 25, offset: int = 0, since: Optional[str] = None
    ) -> List[ProviderRecording]:
        if self.raise_http_error:
            raise httpx.ConnectError("Provider unreachable")
        return self.recordings[offset : offset + limit]

    async def get_recording(self, recording_id: str) -> Optional[ProviderRecording]:
        if self.raise_http_error:
            raise httpx.ConnectError("Provider unreachable")
        for r in self.recordings:
            if r.provider_recording_id == recording_id:
                return r
        return None

    async def get_call_summary(self, call_id: str) -> Optional[ProviderCallSummary]:
        return None

    async def stream_recording_audio(
        self, recording: ProviderRecording
    ) -> AsyncIterator[bytes]:
        yield b"ID3FAKE_MP3_STREAM_BYTES_" * 40

    async def delete_recording(self, recording_id: str) -> bool:
        self.deleted_ids.append(recording_id)
        self.recordings = [
            r for r in self.recordings if r.provider_recording_id != recording_id
        ]
        return True


@pytest.fixture
def fake_provider() -> FakeTelephonyProvider:
    return FakeTelephonyProvider()


@pytest.fixture
def client(fake_provider: FakeTelephonyProvider) -> TestClient:
    get_settings.cache_clear()
    message_service._acked_ids_this_process.clear()
    recording_service._seen_ids.clear()
    recording_service._seen_order.clear()
    app.dependency_overrides[get_telephony_provider] = lambda: fake_provider
    with TestClient(app) as tc:
        yield tc
    app.dependency_overrides.clear()
