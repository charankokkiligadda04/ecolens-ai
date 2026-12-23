"""Awareness posters (#13) & educational recycling quizzes (#16)."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query

from app.db import db
from app.schemas import PosterRequest, QuizGenerateRequest, QuizSubmitRequest
from app.services.waste_service import waste_service

router = APIRouter(prefix="/api", tags=["Posters & Quizzes"])


@router.post("/posters/generate")
async def generate_poster(payload: PosterRequest) -> dict:
    return waste_service.generate_poster(
        topic=payload.topic.strip(),
        audience=payload.audience.strip() or "households",
        language=payload.language,
        client_id=payload.client_id,
    )


@router.get("/posters")
async def list_posters(
    client_id: str = Query("default-client"),
    limit: int = Query(10, ge=1, le=50),
) -> dict:
    return {"posters": db.list_posters(client_id=client_id, limit=limit)}


@router.post("/quiz/generate")
async def generate_quiz(payload: QuizGenerateRequest) -> dict:
    return waste_service.generate_quiz(
        topic=payload.topic.strip(),
        difficulty=payload.difficulty,
        num_questions=payload.num_questions,
        language=payload.language,
        client_id=payload.client_id,
    )


@router.post("/quiz/submit")
async def submit_quiz(payload: QuizSubmitRequest) -> dict:
    bundle = db.get_quiz_bundle(payload.quiz_id)
    if bundle is None:
        raise HTTPException(status_code=404, detail="Quiz session not found or expired.")

    questions = {int(q["id"]): q for q in (bundle.get("questions") or [])}
    score = 0
    results = []
    for ans in payload.answers:
        q = questions.get(int(ans.question_id))
        if not q:
            continue
        correct_idx = int(q.get("correct_index", 0))
        is_correct = int(ans.selected_index) == correct_idx
        if is_correct:
            score += 1
        results.append(
            {
                "question_id": q["id"],
                "question": q.get("question", ""),
                "selected_index": ans.selected_index,
                "correct_index": correct_idx,
                "is_correct": is_correct,
                "explanation": q.get("explanation", ""),
            }
        )

    total = len(questions)
    attempt_id = db.save_quiz_attempt(
        {
            "client_id": payload.client_id,
            "quiz_id": payload.quiz_id,
            "topic": bundle.get("topic", "waste segregation"),
            "difficulty": bundle.get("difficulty", "easy"),
            "language": bundle.get("language", "en"),
            "total_questions": total,
            "score": score,
            "percentage": round((score / total) * 100, 1) if total else 0.0,
            "answers": results,
        }
    )
    return {
        "attempt_id": attempt_id,
        "score": score,
        "total": total,
        "percentage": round((score / total) * 100, 1) if total else 0.0,
        "results": results,
    }


@router.get("/quiz/history")
async def quiz_history(
    client_id: str = Query("default-client"),
    limit: int = Query(20, ge=1, le=50),
) -> dict:
    return {"attempts": db.list_quiz_attempts(client_id=client_id, limit=limit)}
