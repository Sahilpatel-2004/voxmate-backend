from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
import hashlib
import hmac
import logging
from typing import AsyncIterator, Dict, List, Optional

from fastapi import Request
import httpx
from twilio.request_validator import RequestValidator
from twilio.twiml.voice_response import Gather, Hangup, Play, Record, Say, VoiceResponse

from config.settings import get_settings
from models.call_model import ProviderCallSummary
from services.greeting_service import GreetingService

logger = logging.getLogger(__name__)


@dataclass
class ProviderRecording:
    provider_recording_id: str
    provider_call_id: str
    caller_number: Optional[str]
    caller_name: Optional[str]
    call_timestamp: Optional[str]
    call_duration_seconds: Optional[int]
    recording_duration_seconds: int
    audio_format: str
    media_url: str
    status: str = "completed"


@dataclass
class ProviderInstruction:
    content: str
    media_type: str = "application/xml"


class TelephonyProvider(ABC):
    """Provider-independent interface for cloud telephony call flow and recording retrieval."""

    @abstractmethod
    def validate_webhook(self, request: Request, form_data: Dict[str, str]) -> bool:
        ...

    @abstractmethod
    def build_greeting_and_consent_response(
        self,
        consent_action_url: str,
        language: str,
    ) -> ProviderInstruction:
        ...

    @abstractmethod
    def build_start_recording_response(
        self,
        recording_action_url: str,
        max_seconds: int,
        language: str,
    ) -> ProviderInstruction:
        ...

    @abstractmethod
    def build_decline_or_timeout_response(self, reason: str, language: str) -> ProviderInstruction:
        ...

    @abstractmethod
    def build_recording_complete_response(self, language: str) -> ProviderInstruction:
        ...

    @abstractmethod
    async def list_recordings(
        self,
        limit: int = 25,
        offset: int = 0,
        since: Optional[str] = None,
    ) -> List[ProviderRecording]:
        ...

    @abstractmethod
    async def get_recording(self, recording_id: str) -> Optional[ProviderRecording]:
        ...

    @abstractmethod
    async def get_call_summary(self, call_id: str) -> Optional[ProviderCallSummary]:
        ...

    @abstractmethod
    async def stream_recording_audio(
        self, recording: ProviderRecording
    ) -> AsyncIterator[bytes]:
        ...

    @abstractmethod
    async def delete_recording(self, recording_id: str) -> bool:
        ...


class TwilioTelephonyProvider(TelephonyProvider):
    """Twilio Programmable Voice adapter using TwiML + Twilio REST API."""

    BASE_URL = "https://api.twilio.com/2010-04-01"

    def _auth(self) -> tuple[str, str]:
        settings = get_settings()
        return (settings.telephony_account_id, settings.telephony_auth_token)

    def _is_configured(self) -> bool:
        settings = get_settings()
        return bool(
            settings.telephony_account_id.strip()
            and settings.telephony_auth_token.strip()
        )

    def validate_webhook(self, request: Request, form_data: Dict[str, str]) -> bool:
        settings = get_settings()
        if not settings.validate_webhook_signatures:
            return True
        if not settings.telephony_auth_token:
            return False

        signature = request.headers.get("X-Twilio-Signature", "")
        if not signature:
            return False

        # Reconstruct public URL if behind reverse proxy/ngrok
        url = str(request.url)
        if settings.public_base_url.strip():
            base = settings.public_base_url.strip().rstrip("/")
            path_q = request.url.path + (f"?{request.url.query}" if request.url.query else "")
            public_candidate = f"{base}{path_q}"
            validator = RequestValidator(settings.telephony_auth_token)
            if validator.validate(public_candidate, form_data, signature):
                return True

        validator = RequestValidator(settings.telephony_auth_token)
        return validator.validate(url, form_data, signature)

    def _say_language(self, language: str) -> str:
        # Note: Twilio Polly/standard <Say> supports en-IN and hi-IN natively;
        # Gujarati should use prerecorded greetings/gujarati.mp3 via <Play>.
        return {"hi": "hi-IN", "en": "en-IN"}.get(language, "en-IN")

    def build_greeting_and_consent_response(
        self,
        consent_action_url: str,
        language: str,
    ) -> ProviderInstruction:
        resp = VoiceResponse()
        gather = Gather(
            num_digits=1,
            timeout=7,
            action=consent_action_url,
            method="POST",
            action_on_empty_result=True,
        )
        play_url = GreetingService.get_public_greeting_url(language)
        if play_url:
            gather.append(Play(play_url))
        else:
            greeting = GreetingService.get_greeting_text(language)
            gather.append(Say(greeting, language=self._say_language(language)))
        resp.append(gather)

        resp.append(
            Say(
                "No input received. Goodbye.",
                language=self._say_language(language),
            )
        )
        resp.append(Hangup())
        return ProviderInstruction(content=str(resp))

    def build_start_recording_response(
        self,
        recording_action_url: str,
        max_seconds: int,
        language: str,
    ) -> ProviderInstruction:
        resp = VoiceResponse()
        resp.append(
            Record(
                max_length=max_seconds,
                play_beep=True,
                timeout=6,
                trim="trim-silence",
                action=recording_action_url,
                method="POST",
            )
        )
        resp.append(
            Say(
                GreetingService.get_closing_message(),
                language=self._say_language(language),
            )
        )
        resp.append(Hangup())
        return ProviderInstruction(content=str(resp))

    def build_decline_or_timeout_response(
        self, reason: str, language: str
    ) -> ProviderInstruction:
        resp = VoiceResponse()
        msg = (
            "Consent was declined. No recording will be saved. Goodbye."
            if reason == "declined"
            else "Invalid or missing consent input. Goodbye."
        )
        resp.append(Say(msg, language=self._say_language(language)))
        resp.append(Hangup())
        return ProviderInstruction(content=str(resp))

    def build_recording_complete_response(self, language: str) -> ProviderInstruction:
        resp = VoiceResponse()
        resp.append(
            Say(
                GreetingService.get_closing_message(),
                language=self._say_language(language),
            )
        )
        resp.append(Hangup())
        return ProviderInstruction(content=str(resp))

    @staticmethod
    def _clean_number(raw: Optional[str]) -> Optional[str]:
        if not raw:
            return None
        val = raw.strip()
        if not val or val.lower() in {"anonymous", "restricted", "private", "unknown"}:
            return None
        return val

    async def get_call_summary(self, call_id: str) -> Optional[ProviderCallSummary]:
        if not self._is_configured() or not call_id:
            return None
        settings = get_settings()
        url = f"{self.BASE_URL}/Accounts/{settings.telephony_account_id}/Calls/{call_id}.json"
        async with httpx.AsyncClient(timeout=15.0) as client:
            r = await client.get(url, auth=self._auth())
            if r.status_code == 404:
                return None
            r.raise_for_status()
            data = r.json()

        duration = None
        if data.get("duration") is not None:
            try:
                duration = int(data["duration"])
            except (TypeError, ValueError):
                duration = None

        return ProviderCallSummary(
            provider_call_id=data.get("sid", call_id),
            caller_number=self._clean_number(data.get("from")),
            caller_name=data.get("caller_name") or None,
            call_timestamp=data.get("start_time") or data.get("date_created"),
            call_duration_seconds=duration,
            status=data.get("status", "completed"),
        )

    async def list_recordings(
        self,
        limit: int = 25,
        offset: int = 0,
        since: Optional[str] = None,
    ) -> List[ProviderRecording]:
        if not self._is_configured():
            raise RuntimeError(
                "Telephony credentials (TELEPHONY_ACCOUNT_ID / TELEPHONY_AUTH_TOKEN) are not configured."
            )
        settings = get_settings()
        url = f"{self.BASE_URL}/Accounts/{settings.telephony_account_id}/Recordings.json"
        params: Dict[str, str] = {"PageSize": str(min(100, limit + offset))}
        if since:
            params["DateCreated>"] = since[:10]

        async with httpx.AsyncClient(timeout=20.0) as client:
            r = await client.get(url, auth=self._auth(), params=params)
            r.raise_for_status()
            raw_list = r.json().get("recordings", [])

        results: List[ProviderRecording] = []
        for rec in raw_list[offset : offset + limit]:
            rec_sid = rec.get("sid", "")
            call_sid = rec.get("call_sid", "")
            duration = int(rec.get("duration") or 0)
            if not rec_sid or duration < 2:
                continue

            call_summary = await self.get_call_summary(call_sid)
            media_url = f"{self.BASE_URL}/Accounts/{settings.telephony_account_id}/Recordings/{rec_sid}.mp3"

            results.append(
                ProviderRecording(
                    provider_recording_id=rec_sid,
                    provider_call_id=call_sid,
                    caller_number=call_summary.caller_number if call_summary else None,
                    caller_name=call_summary.caller_name if call_summary else None,
                    call_timestamp=(
                        call_summary.call_timestamp
                        if call_summary and call_summary.call_timestamp
                        else rec.get("date_created")
                    ),
                    call_duration_seconds=call_summary.call_duration_seconds if call_summary else None,
                    recording_duration_seconds=duration,
                    audio_format="mp3",
                    media_url=media_url,
                    status=rec.get("status", "completed"),
                )
            )
        return results

    async def get_recording(self, recording_id: str) -> Optional[ProviderRecording]:
        if not self._is_configured():
            raise RuntimeError("Telephony credentials are not configured.")
        settings = get_settings()
        url = f"{self.BASE_URL}/Accounts/{settings.telephony_account_id}/Recordings/{recording_id}.json"
        async with httpx.AsyncClient(timeout=15.0) as client:
            r = await client.get(url, auth=self._auth())
            if r.status_code == 404:
                return None
            r.raise_for_status()
            rec = r.json()

        duration = int(rec.get("duration") or 0)
        call_sid = rec.get("call_sid", "")
        call_summary = await self.get_call_summary(call_sid)
        media_url = f"{self.BASE_URL}/Accounts/{settings.telephony_account_id}/Recordings/{recording_id}.mp3"
        return ProviderRecording(
            provider_recording_id=recording_id,
            provider_call_id=call_sid,
            caller_number=call_summary.caller_number if call_summary else None,
            caller_name=call_summary.caller_name if call_summary else None,
            call_timestamp=(
                call_summary.call_timestamp
                if call_summary and call_summary.call_timestamp
                else rec.get("date_created")
            ),
            call_duration_seconds=call_summary.call_duration_seconds if call_summary else None,
            recording_duration_seconds=duration,
            audio_format="mp3",
            media_url=media_url,
            status=rec.get("status", "completed"),
        )

    async def stream_recording_audio(
        self, recording: ProviderRecording
    ) -> AsyncIterator[bytes]:
        async with httpx.AsyncClient(timeout=60.0, follow_redirects=True) as client:
            async with client.stream("GET", recording.media_url, auth=self._auth()) as resp:
                resp.raise_for_status()
                async for chunk in resp.aiter_bytes(chunk_size=16384):
                    yield chunk

    async def delete_recording(self, recording_id: str) -> bool:
        if not self._is_configured():
            return False
        settings = get_settings()
        url = f"{self.BASE_URL}/Accounts/{settings.telephony_account_id}/Recordings/{recording_id}.json"
        async with httpx.AsyncClient(timeout=15.0) as client:
            r = await client.delete(url, auth=self._auth())
            if r.status_code in (200, 204, 404):
                return True
            r.raise_for_status()
            return True


class ExotelTelephonyProvider(TelephonyProvider):
    """Authorized India-compatible cloud telephony adapter (Exotel +91 DID / Jio forwarding)."""

    def _auth(self) -> tuple[str, str]:
        settings = get_settings()
        return (settings.telephony_account_id, settings.telephony_auth_token)

    def _base_api(self) -> str:
        settings = get_settings()
        return f"https://{settings.exotel_subdomain}/v1/Accounts/{settings.telephony_account_id}"

    def validate_webhook(self, request: Request, form_data: Dict[str, str]) -> bool:
        settings = get_settings()
        if not settings.validate_webhook_signatures:
            return True
        if not settings.telephony_auth_token:
            return False
        # Exotel HMAC-SHA256 / shared webhook token validation header
        sig = request.headers.get("X-Exotel-Signature", "")
        if not sig:
            return False
        payload = "&".join(f"{k}={form_data[k]}" for k in sorted(form_data.keys()))
        expected = hmac.new(
            settings.telephony_auth_token.encode("utf-8"),
            payload.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()
        return hmac.compare_digest(sig, expected)

    def build_greeting_and_consent_response(
        self,
        consent_action_url: str,
        language: str,
    ) -> ProviderInstruction:
        play_url = GreetingService.get_public_greeting_url(language)
        greeting_node = (
            f"<Play>{play_url}</Play>"
            if play_url
            else f"<Say>{GreetingService.get_greeting_text(language)}</Say>"
        )
        xml = (
            '<?xml version="1.0" encoding="UTF-8"?>'
            "<Response>"
            f'<Gather numDigits="1" timeout="7" action="{consent_action_url}" method="POST">'
            f"{greeting_node}"
            "</Gather>"
            "<Say>No input received. Goodbye.</Say><Hangup/>"
            "</Response>"
        )
        return ProviderInstruction(content=xml)

    def build_start_recording_response(
        self,
        recording_action_url: str,
        max_seconds: int,
        language: str,
    ) -> ProviderInstruction:
        xml = (
            '<?xml version="1.0" encoding="UTF-8"?>'
            "<Response>"
            f'<Record maxLength="{max_seconds}" playBeep="true" action="{recording_action_url}" method="POST"/>'
            f"<Say>{GreetingService.get_closing_message()}</Say>"
            "<Hangup/>"
            "</Response>"
        )
        return ProviderInstruction(content=xml)

    def build_decline_or_timeout_response(
        self, reason: str, language: str
    ) -> ProviderInstruction:
        msg = (
            "Consent was declined. Goodbye."
            if reason == "declined"
            else "Consent timeout. Goodbye."
        )
        return ProviderInstruction(
            content=f'<?xml version="1.0" encoding="UTF-8"?><Response><Say>{msg}</Say><Hangup/></Response>'
        )

    def build_recording_complete_response(self, language: str) -> ProviderInstruction:
        return ProviderInstruction(
            content=(
                '<?xml version="1.0" encoding="UTF-8"?><Response>'
                f"<Say>{GreetingService.get_closing_message()}</Say><Hangup/></Response>"
            )
        )

    async def get_call_summary(self, call_id: str) -> Optional[ProviderCallSummary]:
        settings = get_settings()
        if not settings.telephony_account_id or not settings.telephony_auth_token:
            return None
        url = f"{self._base_api()}/Calls/{call_id}.json"
        async with httpx.AsyncClient(timeout=15.0) as client:
            r = await client.get(url, auth=self._auth())
            if r.status_code == 404:
                return None
            r.raise_for_status()
            call = r.json().get("Call", {})
        return ProviderCallSummary(
            provider_call_id=call.get("Sid", call_id),
            caller_number=call.get("From") or None,
            caller_name=None,
            call_timestamp=call.get("DateCreated"),
            call_duration_seconds=int(call["Duration"]) if call.get("Duration") else None,
            status=call.get("Status", "completed"),
        )

    async def list_recordings(
        self,
        limit: int = 25,
        offset: int = 0,
        since: Optional[str] = None,
    ) -> List[ProviderRecording]:
        settings = get_settings()
        if not settings.telephony_account_id or not settings.telephony_auth_token:
            raise RuntimeError("Exotel credentials are not configured.")
        url = f"{self._base_api()}/Calls.json"
        params = {"PageSize": str(min(100, limit + offset))}
        async with httpx.AsyncClient(timeout=20.0) as client:
            r = await client.get(url, auth=self._auth(), params=params)
            r.raise_for_status()
            calls = r.json().get("Calls", [])

        recordings: List[ProviderRecording] = []
        for c in calls[offset : offset + limit]:
            rec_url = c.get("RecordingUrl")
            call_sid = c.get("Sid", "")
            dur = int(c.get("Duration") or 0)
            if not rec_url or dur < 2:
                continue
            recordings.append(
                ProviderRecording(
                    provider_recording_id=f"exo_{call_sid}",
                    provider_call_id=call_sid,
                    caller_number=c.get("From") or None,
                    caller_name=None,
                    call_timestamp=c.get("DateCreated"),
                    call_duration_seconds=dur,
                    recording_duration_seconds=dur,
                    audio_format="mp3",
                    media_url=rec_url,
                    status=c.get("Status", "completed"),
                )
            )
        return recordings

    async def get_recording(self, recording_id: str) -> Optional[ProviderRecording]:
        call_sid = recording_id.removeprefix("exo_")
        summary = await self.get_call_summary(call_sid)
        if not summary:
            return None
        all_recs = await self.list_recordings(limit=50)
        for rec in all_recs:
            if rec.provider_recording_id == recording_id:
                return rec
        return None

    async def stream_recording_audio(
        self, recording: ProviderRecording
    ) -> AsyncIterator[bytes]:
        async with httpx.AsyncClient(timeout=60.0, follow_redirects=True) as client:
            async with client.stream("GET", recording.media_url, auth=self._auth()) as resp:
                resp.raise_for_status()
                async for chunk in resp.aiter_bytes(chunk_size=16384):
                    yield chunk

    async def delete_recording(self, recording_id: str) -> bool:
        # Exotel retention is managed by Exotel account retention settings if DELETE API unavailable.
        logger.info("Exotel delete_recording invoked for %s", recording_id)
        return True


def get_telephony_provider() -> TelephonyProvider:
    settings = get_settings()
    if settings.telephony_provider == "exotel":
        return ExotelTelephonyProvider()
    return TwilioTelephonyProvider()
