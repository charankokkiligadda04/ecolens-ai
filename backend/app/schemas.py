"""Pydantic request/response schemas and the standardized 5-category enum."""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, Field


class WasteCategory(str, Enum):
    biodegradable = "biodegradable"
    recyclable = "recyclable"
    hazardous = "hazardous"
    electronic = "electronic"
    residual = "residual"


class RAGSource(BaseModel):
    source: str
    section: str
    score: float
    excerpt: str
    chunk_id: str | None = None
    title: str | None = None
    source_url: str | None = None
    organization: str | None = None
    verified: bool = False
    updated: str | None = None


class ClassifiedItem(BaseModel):
    item_name: str
    material: str
    category: WasteCategory
    bin_label: str
    color: str
    confidence: float = Field(ge=0.0, le=1.0)
    contamination_note: str | None = None
    explanation: str
    disposal_steps: list[str]
    recycling_reuse_tips: list[str]
    waste_reduction_tip: str | None = None
    is_ewaste: bool = False
    safety_warning: str | None = None
    bbox: list[float] | None = None
    point: list[float] | None = None
    polygon: list[list[float]] | None = None
    material_group: str | None = None
    visual_type: str | None = None
    confidence_level: str | None = None
    uncertainty: float | None = None
    is_uncertain: bool = False
    is_unknown: bool = False


class ClassificationResponse(BaseModel):
    id: str | None = None
    input_type: Literal["image", "text"]
    input_summary: str
    language: str
    needs_retake: bool = False
    retake_message: str | None = None
    items: list[ClassifiedItem]
    rag_sources: list[RAGSource] = Field(default_factory=list)
    ai_model: str | None = None
    image_quality: dict[str, Any] | None = None
    quality_warnings: list[str] = Field(default_factory=list)
    created_at: datetime


class TextClassifyRequest(BaseModel):
    text: str = Field(min_length=2, max_length=500)
    language: str = "en"
    client_id: str = "default-client"


class CompostRequest(BaseModel):
    waste_types: list[str] = Field(default_factory=lambda: ["vegetable peels", "fruit peels", "tea leaves"])
    living_space: Literal["apartment", "balcony", "terrace", "garden"] = "balcony"
    language: str = "en"
    client_id: str = "default-client"


class ReuseRequest(BaseModel):
    item: str = Field(min_length=2, max_length=200)
    skill_level: Literal["easy", "medium", "hard"] = "easy"
    language: str = "en"
    client_id: str = "default-client"


class HouseholdPlanRequest(BaseModel):
    household_size: int = Field(ge=1, le=25, default=4)
    living_space: Literal["apartment", "independent", "hostel"] = "apartment"
    primary_waste_challenges: list[str] = Field(default_factory=list)
    has_compost_interest: bool = True
    language: str = "en"
    client_id: str = "default-client"


class PosterRequest(BaseModel):
    topic: str = Field(min_length=2, max_length=120)
    audience: str = "households"
    language: str = "en"
    client_id: str = "default-client"


class QuizGenerateRequest(BaseModel):
    topic: str = "general waste segregation"
    difficulty: Literal["easy", "medium", "hard"] = "easy"
    num_questions: int = Field(ge=3, le=10, default=5)
    language: str = "en"
    client_id: str = "default-client"


class QuizAnswerSubmission(BaseModel):
    question_id: int
    selected_index: int = Field(ge=0, le=3)


class QuizSubmitRequest(BaseModel):
    quiz_id: str
    answers: list[QuizAnswerSubmission]
    client_id: str = "default-client"


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=1500)
    session_id: str | None = None
    language: str = "en"
    client_id: str = "default-client"
    classification_id: str | None = None
    input_mode: Literal["text", "voice"] = "text"


class ChatResponse(BaseModel):
    session_id: str
    title: str
    reply: str
    language: str
    rag_sources: list[RAGSource] = Field(default_factory=list)
    linked_item: str | None = None
    created_at: datetime


class VoiceSpeakRequest(BaseModel):
    text: str = Field(min_length=1, max_length=1200)
    language: str = "en"


class HealthResponse(BaseModel):
    status: str
    app: str
    groq_configured: bool
    db_mode: str
    rag_mode: str
    rag_chunks: int
    langfuse_configured: bool
    models: dict[str, str]
    supported_languages: dict[str, dict[str, str]]
    extra: dict[str, Any] = Field(default_factory=dict)


class SignupRequest(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    email: str = Field(min_length=5, max_length=160)
    password: str = Field(min_length=6, max_length=128)
    preferred_language: str = "en"


class LoginRequest(BaseModel):
    email: str = Field(min_length=5, max_length=160)
    password: str = Field(min_length=1, max_length=128)


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=6, max_length=128)


class ForgotPasswordRequest(BaseModel):
    email: str = Field(min_length=5, max_length=160)


class ResetPasswordRequest(BaseModel):
    token: str = Field(min_length=10, max_length=256)
    new_password: str = Field(min_length=6, max_length=128)


class UserInfo(BaseModel):
    id: str
    name: str
    email: str
    preferred_language: str = "en"


class AuthResponse(BaseModel):
    token: str
    user: UserInfo
