"""Multi-turn RAG-powered Eco-Chatbot routes (#17) — strictly private per user."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query

from app.db import db
from app.routers.auth import require_user, user_scope_id
from app.schemas import ChatRequest, ChatResponse
from app.services.chat_service import chat_service

router = APIRouter(prefix="/api/chat", tags=["Eco-Chatbot"])


@router.post("", response_model=ChatResponse)
async def chat(payload: ChatRequest, user: dict = Depends(require_user)) -> ChatResponse:
    return chat_service.reply(
        message=payload.message.strip(),
        session_id=payload.session_id,
        language=payload.language,
        client_id=user_scope_id(user),
        classification_id=payload.classification_id,
        input_mode=payload.input_mode,
    )


@router.get("/sessions")
async def list_sessions(
    limit: int = Query(30, ge=1, le=100),
    user: dict = Depends(require_user),
) -> dict:
    sessions = db.list_chat_sessions(client_id=user_scope_id(user), limit=limit)
    summaries = [
        {
            "id": s["id"],
            "title": s.get("title", "Eco Chat"),
            "language": s.get("language", "en"),
            "linked_classification_id": s.get("linked_classification_id"),
            "message_count": len(s.get("messages") or []),
            "updated_at": s.get("updated_at"),
        }
        for s in sessions
    ]
    return {"sessions": summaries}


@router.get("/sessions/{session_id}")
async def get_session(
    session_id: str,
    user: dict = Depends(require_user),
) -> dict:
    session = db.get_chat_session(session_id, client_id=user_scope_id(user))
    if session is None:
        raise HTTPException(status_code=404, detail="Chat session not found.")
    return session


@router.delete("/sessions/{session_id}")
async def delete_session(
    session_id: str,
    user: dict = Depends(require_user),
) -> dict:
    deleted = db.delete_chat_session(session_id, user_scope_id(user))
    if not deleted:
        raise HTTPException(status_code=404, detail="Chat session not found.")
    return {"deleted": True, "id": session_id}
