from __future__ import annotations

from pathlib import Path
from typing import Dict, Optional

from config.settings import get_settings


EXACT_DEFAULT_GREETINGS: Dict[str, str] = {
    "gu": (
        "નમસ્તે, હું સાહિલનો ઓટોમેટિક આસિસ્ટન્ટ છું. સાહિલ અત્યારે વ્યસ્ત છે. "
        "તમે તમારો મેસેજ મને આપી શકો છો. હું સાહિલ સુધી પહોંચાડી દઈશ. "
        "તમારો મેસેજ રેકોર્ડ કરવાની પરવાનગી આપવા માટે એક દબાવો."
    ),
    "hi": (
        "नमस्ते, मैं साहिल का ऑटोमैटिक असिस्टेंट हूँ। साहिल अभी व्यस्त हैं। "
        "आप अपना संदेश मुझे बता सकते हैं। मैं आपका संदेश साहिल तक पहुँचा दूँगा। "
        "रिकॉर्डिंग की अनुमति देने के लिए एक दबाएँ।"
    ),
    "en": (
        "Hello, I am Sahil's automatic assistant. Sahil is unavailable right now. "
        "You can leave your message with me, and I will pass it on to Sahil. "
        "Press one to consent to recording your message."
    ),
}

CLOSING_MESSAGE = "Thank you. Your message has been recorded."

GREETING_FILENAMES: Dict[str, str] = {
    "gu": "gujarati.mp3",
    "hi": "hindi.mp3",
    "en": "english.mp3",
}


class GreetingService:
    """Provides greeting text, prerecorded audio availability checks, and public Play URLs."""

    @staticmethod
    def get_greeting_text(language: Optional[str] = None) -> str:
        settings = get_settings()
        lang = language or settings.default_language
        owner = settings.owner_name.strip() or "Sahil"
        base = EXACT_DEFAULT_GREETINGS.get(lang, EXACT_DEFAULT_GREETINGS["en"])
        if owner.lower() == "sahil":
            return base
        if lang == "gu":
            return base.replace("સાહિલ", owner)
        if lang == "hi":
            return base.replace("साहिल", owner)
        return base.replace("Sahil", owner)

    @staticmethod
    def get_closing_message() -> str:
        return CLOSING_MESSAGE

    @staticmethod
    def get_greeting_file(language: Optional[str] = None) -> Optional[Path]:
        settings = get_settings()
        lang = language or settings.default_language
        filename = GREETING_FILENAMES.get(lang)
        if not filename:
            return None
        path = (settings.greetings_dir / filename).resolve()
        if path.exists() and path.is_file() and path.stat().st_size >= 512:
            return path
        return None

    @staticmethod
    def available_prerecorded_files() -> Dict[str, bool]:
        return {
            lang: GreetingService.get_greeting_file(lang) is not None
            for lang in ("gu", "hi", "en")
        }

    @staticmethod
    def get_public_greeting_url(language: Optional[str] = None) -> Optional[str]:
        settings = get_settings()
        lang = language or settings.default_language
        file_path = GreetingService.get_greeting_file(lang)
        if file_path is None:
            return None
        base = settings.public_base_url.strip().rstrip("/")
        if not base:
            return None
        return f"{base}/telephony/greetings/{file_path.name}"
