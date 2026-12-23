"""Multi-turn RAG-powered Eco-Chatbot routes (#17)."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query

from app.db import db
from app.schemas import ChatRequest, ChatResponse
from app.services.chat_service import chat_service

router = APIRouter(prefix="/api/chat", tags=["Eco-Chatbot"])


@router.post("", response_model=ChatResponse)
async def chat(payload: ChatRequest) -> ChatResponse:
    return chat_service.reply(
        message=payload.message.strip(),
        session_id=payload.session_id,
        language=payload.language,
        client_id=payload.client_id,
        classification_id=payload.classification_id,
        input_mode=payload.input_mode,
    )


@router.get("/sessions")
async def list_sessions(
    client_id: str = Query("default-client"),
    limit: int = Query(30, ge=1, le=100),
) -> dict:
    sessions = db.list_chat_sessions(client_id=client_id, limit=limit)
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
    client_id: str = Query("default-client"),
) -> dict:
    session = db.get_chat_session(session_id, client_id=client_id)
    if session is None:
        raise HTTPException(status_code=404, detail="Chat session not found.")
    return session


@router.delete("/sessions/{session_id}")
async def delete_session(
    session_id: str,
    client_id: str = Query("default-client"),
) -> dict:
    deleted = db.delete_chat_session(session_id, client_id=client_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Chat session not found.")
    return {"deleted": True, "id": session_id}
