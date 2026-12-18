from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: str = "development"
    port: int = 8000
    public_base_url: str = ""

    telephony_provider: Literal["twilio", "exotel"] = "twilio"
    telephony_account_id: str = ""
    telephony_auth_token: str = ""
    telephony_phone_number: str = ""
    # Optional Exotel subdomain/cluster if TELEPHONY_PROVIDER=exotel (e.g. api.exotel.com)
    exotel_subdomain: str = "api.exotel.com"
    validate_webhook_signatures: bool = True

    owner_name: str = "Sahil"
    assistant_name: str = "VoxMate"
    owner_phone_number: str = ""
    default_language: Literal["gu", "hi", "en"] = "gu"
    requested_ring_timeout: int = Field(default=15, ge=5, le=30)
    max_recording_seconds: int = Field(default=120, ge=15, le=300)
    delete_remote_after_sync: bool = False

    # Required Bearer secret shared with the owner's VoxMate Flutter app
    owner_api_secret: str = ""

    greetings_dir: Path = BASE_DIR / "greetings"


@lru_cache
def get_settings() -> Settings:
    return Settings()
