"""Multi-turn RAG-powered Eco-Chatbot service with optional scanned-item context (#17)."""

from __future__ import annotations

import threading
import time

from app.config import language_name, normalize_language, settings
from app.db import db, utcnow
from app.schemas import ChatResponse, RAGSource
from app.services.llm_service import llm_service
from app.services.rag_service import rag_service

_CHAT_CACHE_TTL_S = 900.0  # 15 min cache for identical single-turn context-free questions
_CHAT_CACHE_MAX = 200


class ChatService:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._cache: dict[tuple[str, str], tuple[float, str]] = {}
        self._inflight: dict[tuple[str, str], threading.Event] = {}

    def _call_llm_coalesced(self, cache_key: tuple[str, str] | None, llm_messages: list[dict]) -> str:
        if cache_key is None:
            return llm_service.chat_text(
                llm_messages,
                temperature=0.35,
                max_tokens=700,
                trace_name="eco-chatbot-rag",
            )
        while True:
            with self._lock:
                cached = self._cache.get(cache_key)
                if cached and (time.monotonic() - cached[0]) < _CHAT_CACHE_TTL_S:
                    return cached[1]
                evt = self._inflight.get(cache_key)
                if evt is None:
                    evt = threading.Event()
                    self._inflight[cache_key] = evt
                    is_owner = True
                    break
                is_owner = False
            evt.wait(timeout=35.0)
        try:
            reply = llm_service.chat_text(
                llm_messages,
                temperature=0.35,
                max_tokens=700,
                trace_name="eco-chatbot-rag",
            )
            with self._lock:
                if len(self._cache) >= _CHAT_CACHE_MAX:
                    oldest_key = min(self._cache, key=lambda k: self._cache[k][0])
                    self._cache.pop(oldest_key, None)
                self._cache[cache_key] = (time.monotonic(), reply)
            return reply
        finally:
            with self._lock:
                self._inflight.pop(cache_key, None)
            evt.set()
    def reply(
        self,
        *,
        message: str,
        session_id: str | None,
        language: str,
        client_id: str,
        classification_id: str | None = None,
        input_mode: str = "text",
    ) -> ChatResponse:
        lang = normalize_language(language)
        lang_label = language_name(lang)

        session = db.get_chat_session(session_id, client_id) if session_id else None
        if session is None:
            title = message.strip()[:48] + ("..." if len(message.strip()) > 48 else "")
            session_id = db.create_chat_session(
                client_id=client_id,
                title=title or "Eco Chat",
                language=lang,
                linked_classification_id=classification_id,
            )
            session = db.get_chat_session(session_id, client_id) or {"messages": [], "title": title}

        linked_id = classification_id or session.get("linked_classification_id")
        linked_record = db.get_classification(linked_id, client_id) if linked_id else None
        linked_summary = ""
        linked_item_name = None
        if linked_record:
            linked_item_name = linked_record.get("item_name")
            linked_summary = (
                f"\nUser's recently scanned item context:\n"
                f"- Item: {linked_item_name}\n"
                f"- Category: {linked_record.get('primary_category')} ({linked_record.get('bin_label')})\n"
                f"- Reason: {linked_record.get('explanation')}\n"
                f"- Safety warning: {linked_record.get('safety_warning') or 'None'}\n"
            )

        rag_query = f"{linked_item_name or ''} {message}".strip()
        chunks = rag_service.search(rag_query, language=lang)
        rag_sources = [
            RAGSource(
                source=c["source"],
                section=c["section"],
                score=float(c["score"]),
                excerpt=c["excerpt"],
                chunk_id=c.get("chunk_id"),
                title=c.get("title"),
                source_url=c.get("url"),
                organization=c.get("organization"),
                verified=bool(c.get("verified")),
                updated=c.get("updated"),
            )
            for c in chunks
        ]
        rag_context = "\n\n---\n\n".join(
            f"[{c['source']} | {c['section']}]\n{c['full_content']}" for c in chunks
        )

        system_prompt = (
            f"You are EcoLens AI, a friendly, concise, safety-first waste segregation, recycling, "
            f"composting, and e-waste assistant.\n"
            f"STRICT LANGUAGE RULE: Write your ENTIRE response strictly in {lang_label} script only. "
            f"Do not mix English sentences unless the user selected English.\n"
            f"RESPONSE ORGANIZATION RULE (IMPORTANT):\n"
            f"- Answer the user's exact question FIRST in 1 clear sentence.\n"
            f"- Organize details cleanly with short bullet points (•) or numbered steps (1., 2., 3.) and blank lines between sections.\n"
            f"- NEVER output Markdown pipe tables (`| col | col |`) or raw heading hashes (`###`).\n"
            f"- When providing external source links, format each cleanly as its own bullet:\n"
            f"  • Source Title — brief 1-line description: [Visit site](https://official-domain)\n"
            f"- Only share official root/well-known links you are confident exist (e.g., epa.gov, who.int, unep.org, cpcb.nic.in) — do not invent deep broken URLs.\n"
            f"- For greetings / 'how can you help', briefly list what you can do (waste sorting, safe disposal, composting, DIY reuse, e-waste safety, multilingual voice) and invite a question.\n"
            f"- For waste/disposal questions, include: Bin/Category, Short Steps, and Safety/Reuse Tip when relevant.\n"
            f"- Keep responses focused, crisp, and easy to read (under ~180 words unless the user asks for deep detail).\n"
            f"OFF-TOPIC RULE: If the user asks something completely unrelated to waste, recycling, composting, "
            f"e-waste, reuse, or environmental sustainability (e.g., movies, sports, coding, math, politics, gibberish), "
            f"politely reply in {lang_label} explaining that EcoLens AI specializes in waste segregation & sustainability "
            f"and invite them to ask a related question.\n"
            f"Ground your answer in the knowledge base rules below when relevant; if unsure about a local city "
            f"rule, state that honestly in {lang_label}.\n"
            f"{linked_summary}\n"
            f"Knowledge Base (RAG):\n{rag_context}"
        )

        # Trim history to protect Groq free-tier token budget
        recent_messages = (session.get("messages") or [])[-settings.max_chat_history :]
        llm_messages = [{"role": "system", "content": system_prompt}]
        for m in recent_messages:
            if m.get("role") in ("user", "assistant"):
                llm_messages.append({"role": m["role"], "content": m["content"]})
        llm_messages.append({"role": "user", "content": message})

        is_single_turn_public = (not recent_messages) and (not linked_item_name)
        cache_key = (" ".join(message.lower().split()), lang) if is_single_turn_public else None
        assistant_reply = self._call_llm_coalesced(cache_key, llm_messages)

        db.append_chat_message(session_id, "user", message, input_mode=input_mode)
        db.append_chat_message(
            session_id,
            "assistant",
            assistant_reply,
            input_mode="text",
            rag_sources=[s.model_dump() for s in rag_sources],
        )

        return ChatResponse(
            session_id=session_id,
            title=session.get("title", "Eco Chat"),
            reply=assistant_reply,
            language=lang,
            rag_sources=rag_sources,
            linked_item=linked_item_name,
            created_at=utcnow(),
        )


chat_service = ChatService()
