"""Multilingual Voice Assistant Service (#18).

- STT: Groq Whisper API (Telugu, Hindi, English, Tamil, Kannada, etc.)
- TTS fallback: lightweight gTTS MP3 stream for devices missing regional browser voices
"""

from __future__ import annotations

import io
import re

from app.config import SUPPORTED_LANGUAGES, normalize_language
from app.services.llm_service import llm_service


def _clean_for_speech(text: str) -> str:
    """Strip markdown symbols so spoken voice sounds natural."""
    cleaned = re.sub(r"[*_`#>]+", " ", text)
    cleaned = re.sub(r"\[([^\]]+)\]\([^\)]+\)", r"\1", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned[:1000]


class VoiceService:
    def transcribe(
        self, audio_bytes: bytes, filename: str, language: str | None = None
    ) -> dict[str, str]:
        lang = normalize_language(language) if language else None
        transcript = llm_service.transcribe_audio(audio_bytes, filename, language=lang)
        return {"text": transcript, "language": lang or "auto"}

    def speak_mp3(self, text: str, language: str = "en") -> bytes:
        from gtts import gTTS

        lang = normalize_language(language)
        tts_code = SUPPORTED_LANGUAGES[lang]["tts_code"]
        spoken = _clean_for_speech(text)
        if not spoken:
            raise ValueError("No speakable text provided.")
        buf = io.BytesIO()
        gTTS(text=spoken, lang=tts_code, slow=False).write_to_fp(buf)
        return buf.getvalue()


voice_service = VoiceService()
