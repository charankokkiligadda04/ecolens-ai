"""Multilingual Voice Assistant routes (#18): Groq Whisper STT + lightweight gTTS fallback."""

from __future__ import annotations

from fastapi import APIRouter, Depends, File, Form, HTTPException, Response, UploadFile
from starlette.concurrency import run_in_threadpool

from app.config import settings
from app.routers.auth import require_user
from app.schemas import VoiceSpeakRequest
from app.security import validate_audio_upload
from app.services.voice_service import voice_service

router = APIRouter(prefix="/api/voice", tags=["Voice Assistant"])


@router.post("/transcribe")
async def transcribe_voice(
    file: UploadFile = File(...),
    language: str | None = Form(None),
    user: dict = Depends(require_user),
) -> dict:
    audio_bytes = await file.read()
    if not audio_bytes:
        raise HTTPException(status_code=400, detail="Uploaded audio recording is empty.")
    max_bytes = settings.max_audio_mb * 1024 * 1024
    if len(audio_bytes) > max_bytes:
        raise HTTPException(
            status_code=413,
            detail=f"Audio file is too large. Maximum allowed size is {settings.max_audio_mb} MB.",
        )
    audio_error = validate_audio_upload(audio_bytes, file.content_type)
    if audio_error:
        raise HTTPException(status_code=400, detail=audio_error)
    return await run_in_threadpool(
        voice_service.transcribe,
        audio_bytes=audio_bytes,
        filename=file.filename or "voice.webm",
        language=language,
    )


@router.post("/speak")
def speak_text(payload: VoiceSpeakRequest) -> Response:
    try:
        mp3_bytes = voice_service.speak_mp3(text=payload.text, language=payload.language)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=502,
            detail=f"Voice synthesis failed: {exc}",
        ) from exc
    return Response(content=mp3_bytes, media_type="audio/mpeg")
