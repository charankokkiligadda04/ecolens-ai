"""Waste classification routes: strictly scoped to the signed-in user (#1-#7)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from starlette.concurrency import run_in_threadpool

from app.config import settings
from app.routers.auth import require_user, user_scope_id
from app.security import sniff_image_mime
from app.schemas import ClassificationResponse, TextClassifyRequest
from app.services.waste_service import waste_service

router = APIRouter(prefix="/api/classify", tags=["Classification"])

ALLOWED_IMAGE_TYPES = {"image/jpeg", "image/jpg", "image/png", "image/webp"}


@router.post("/image", response_model=ClassificationResponse)
async def classify_image(
    file: UploadFile = File(...),
    language: str = Form("en"),
    user: dict = Depends(require_user),
) -> ClassificationResponse:
    content_type = (file.content_type or "").lower()
    if content_type not in ALLOWED_IMAGE_TYPES:
        raise HTTPException(
            status_code=400,
            detail="Unsupported image format. Please upload a JPG, PNG, or WebP photo.",
        )

    image_bytes = await file.read()
    max_bytes = settings.max_image_mb * 1024 * 1024
    if not image_bytes:
        raise HTTPException(status_code=400, detail="Uploaded image file is empty.")
    if len(image_bytes) > max_bytes:
        raise HTTPException(
            status_code=413,
            detail=f"Image is too large. Maximum allowed size is {settings.max_image_mb} MB.",
        )

    # Trust the file signature over the declared content type.
    sniffed = sniff_image_mime(image_bytes)
    if sniffed is None:
        raise HTTPException(
            status_code=400,
            detail="File content is not a valid JPG, PNG, or WebP image.",
        )
    mime = sniffed
    # Run the blocking AI call in the threadpool so other users are served concurrently.
    return await run_in_threadpool(
        waste_service.classify_image,
        image_bytes=image_bytes,
        mime_type=mime,
        filename=file.filename or "waste_photo.jpg",
        language=language,
        client_id=user_scope_id(user),
    )


@router.post("/text", response_model=ClassificationResponse)
def classify_text(
    payload: TextClassifyRequest,
    user: dict = Depends(require_user),
) -> ClassificationResponse:
    return waste_service.classify_text(
        text=payload.text.strip(),
        language=payload.language,
        client_id=user_scope_id(user),
    )
