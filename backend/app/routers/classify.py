"""Waste classification routes: unseen photo upload (#1-#7) & text description."""

from __future__ import annotations

from fastapi import APIRouter, File, Form, HTTPException, UploadFile

from app.config import settings
from app.schemas import ClassificationResponse, TextClassifyRequest
from app.services.waste_service import waste_service

router = APIRouter(prefix="/api/classify", tags=["Classification"])

ALLOWED_IMAGE_TYPES = {"image/jpeg", "image/jpg", "image/png", "image/webp"}


@router.post("/image", response_model=ClassificationResponse)
async def classify_image(
    file: UploadFile = File(...),
    language: str = Form("en"),
    client_id: str = Form("default-client"),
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

    mime = "image/jpeg" if content_type == "image/jpg" else content_type
    return waste_service.classify_image(
        image_bytes=image_bytes,
        mime_type=mime,
        filename=file.filename or "waste_photo.jpg",
        language=language,
        client_id=client_id,
    )


@router.post("/text", response_model=ClassificationResponse)
async def classify_text(payload: TextClassifyRequest) -> ClassificationResponse:
    return waste_service.classify_text(
        text=payload.text.strip(),
        language=payload.language,
        client_id=payload.client_id,
    )
