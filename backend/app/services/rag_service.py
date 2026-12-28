"""RAG Knowledge Base & Retrieval Service.

Follows the PPT pattern (HuggingFace sentence-transformers/all-MiniLM-L6-v2 + FAISS IndexFlatIP)
with pluggable low-RAM fallbacks (`hf_api` and pure-Python `tfidf`) for Render's 512 MB free tier.
"""

from __future__ import annotations

import logging
import math
import re
import time
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import httpx

from app.config import DATA_DIR, DOCS_DIR, settings
from app.metrics import RAG_RETRIEVAL_DURATION, RAG_RETRIEVALS_TOTAL, RAG_TOP_SCORE

logger = logging.getLogger(__name__)

_TOKEN_RE = re.compile(r"[a-z0-9]{2,}")
_STOPWORDS = {
    "the", "and", "for", "with", "that", "this", "from", "are", "was", "were",
    "have", "has", "not", "but", "can", "into", "your", "you", "they", "them",
    "their", "what", "how", "why", "when", "where", "which", "who", "put", "use",
    "all", "any", "one", "two", "more", "most", "out", "off", "over", "under",
}


@dataclass
class Chunk:
    source: str
    section: str
    content: str


def _tokenize(text: str) -> list[str]:
    return [t for t in _TOKEN_RE.findall(text.lower()) if t not in _STOPWORDS]


def _chunk_markdown(path: Path, max_chars: int = 750) -> list[Chunk]:
    rel = path.relative_to(DOCS_DIR).as_posix()
    raw = path.read_text(encoding="utf-8")
    section = path.stem.replace("_", " ").title()
    buffer: list[str] = []
    chunks: list[Chunk] = []

    def flush() -> None:
        text = "\n".join(buffer).strip()
        if not text:
            return
        if len(text) <= max_chars:
            chunks.append(Chunk(source=rel, section=section, content=text))
        else:
            # Split long sections on paragraph boundaries
            paras = [p.strip() for p in text.split("\n\n") if p.strip()]
            cur = ""
            for p in paras:
                if cur and len(cur) + len(p) + 2 > max_chars:
                    chunks.append(Chunk(source=rel, section=section, content=cur))
                    cur = p
                else:
                    cur = f"{cur}\n\n{p}".strip()
            if cur:
                chunks.append(Chunk(source=rel, section=section, content=cur))
        buffer.clear()

    for line in raw.splitlines():
        if line.startswith("#"):
            flush()
            section = line.lstrip("#").strip() or section
        else:
            buffer.append(line)
    flush()
    return chunks


class RAGService:
    """Indexes Markdown waste-management docs and retrieves top-k grounded chunks."""

    def __init__(self) -> None:
        self.chunks: list[Chunk] = []
        self._active_mode: str = "tfidf"
        self._st_model: Any = None
        self._faiss_index: Any = None
        self._idf: dict[str, float] = {}
        self._tfidf_vecs: list[dict[str, float]] = []
        self._initialized = False

    def initialize(self) -> None:
        if self._initialized:
            return
        self.chunks = self._load_docs()
        self._build_tfidf_index()
        mode = settings.embedding_mode

        if mode == "local":
            if self._try_init_local_faiss():
                self._active_mode = "local-faiss"
            else:
                logger.warning(
                    "Falling back from 'local' FAISS mode to lightweight 'tfidf' retrieval."
                )
                self._active_mode = "tfidf"
        elif mode == "hf_api" and settings.hf_api_token:
            if self._try_init_hf_api_faiss():
                self._active_mode = "hf-api-faiss"
            else:
                self._active_mode = "tfidf"
        else:
            self._active_mode = "tfidf"

        self._initialized = True
        logger.info(
            "RAG initialized in mode='%s' with %d chunks from %s.",
            self._active_mode,
            len(self.chunks),
            DOCS_DIR,
        )

    @property
    def active_mode(self) -> str:
        return self._active_mode

    @property
    def chunk_count(self) -> int:
        return len(self.chunks)

    def _load_docs(self) -> list[Chunk]:
        if not DOCS_DIR.exists():
            logger.warning("Docs directory not found at %s", DOCS_DIR)
            return []
        loaded: list[Chunk] = []
        for md_file in sorted(DOCS_DIR.rglob("*.md")):
            loaded.extend(_chunk_markdown(md_file))
        return loaded

    def _build_tfidf_index(self) -> None:
        doc_tokens = [_tokenize(f"{c.section} {c.content}") for c in self.chunks]
        n = max(len(doc_tokens), 1)
        df: Counter[str] = Counter()
        for toks in doc_tokens:
            for tok in set(toks):
                df[tok] += 1
        self._idf = {tok: math.log((n + 1) / (freq + 1)) + 1.0 for tok, freq in df.items()}
        self._tfidf_vecs = []
        for toks in doc_tokens:
            tf = Counter(toks)
            total = max(len(toks), 1)
            vec = {tok: (cnt / total) * self._idf.get(tok, 1.0) for tok, cnt in tf.items()}
            norm = math.sqrt(sum(v * v for v in vec.values())) or 1.0
            self._tfidf_vecs.append({tok: v / norm for tok, v in vec.items()})

    def _try_init_local_faiss(self) -> bool:
        try:
            import faiss  # type: ignore[import-untyped]
            import numpy as np
            from sentence_transformers import SentenceTransformer

            if not self.chunks:
                return False
            self._st_model = SentenceTransformer(settings.embedding_model)
            texts = [f"{c.section}\n{c.content}" for c in self.chunks]
            vectors = self._st_model.encode(texts, normalize_embeddings=True)
            vectors = np.asarray(vectors, dtype="float32")
            index = faiss.IndexFlatIP(vectors.shape[1])
            index.add(vectors)
            self._faiss_index = index

            DATA_DIR.mkdir(parents=True, exist_ok=True)
            faiss.write_index(index, str(DATA_DIR / "faiss_index.bin"))
            return True
        except Exception as exc:
            logger.warning("Local sentence-transformers/FAISS unavailable: %s", exc)
            return False

    def _try_init_hf_api_faiss(self) -> bool:
        try:
            import faiss  # type: ignore[import-untyped]
            import numpy as np

            if not self.chunks:
                return False
            texts = [f"{c.section}\n{c.content}" for c in self.chunks]
            vectors = self._hf_embed(texts)
            arr = np.asarray(vectors, dtype="float32")
            norms = np.linalg.norm(arr, axis=1, keepdims=True)
            norms[norms == 0] = 1.0
            arr = arr / norms
            index = faiss.IndexFlatIP(arr.shape[1])
            index.add(arr)
            self._faiss_index = index
            return True
        except Exception as exc:
            logger.warning("HF Inference API embeddings unavailable: %s", exc)
            return False

    def _hf_embed(self, texts: list[str]) -> list[list[float]]:
        url = f"https://api-inference.huggingface.co/pipeline/feature-extraction/{settings.embedding_model}"
        headers = {"Authorization": f"Bearer {settings.hf_api_token}"}
        with httpx.Client(timeout=25.0) as client:
            resp = client.post(url, headers=headers, json={"inputs": texts})
            resp.raise_for_status()
            data = resp.json()
        # Mean-pool if token-level embeddings are returned
        pooled: list[list[float]] = []
        for item in data:
            if item and isinstance(item[0], list):
                dim = len(item[0])
                avg = [sum(tok[i] for tok in item) / len(item) for i in range(dim)]
                pooled.append(avg)
            else:
                pooled.append(item)
        return pooled

    def search(self, query: str, top_k: int | None = None) -> list[dict[str, Any]]:
        if not self._initialized:
            self.initialize()
        if not self.chunks or not query.strip():
            return []
        t0 = time.perf_counter()
        k = min(top_k or settings.rag_top_k, len(self.chunks))
        mode_used = "tfidf"
        results: list[dict[str, Any]] | None = None

        if self._active_mode == "local-faiss" and self._st_model is not None and self._faiss_index is not None:
            try:
                import numpy as np

                q_vec = self._st_model.encode([query], normalize_embeddings=True)
                scores, ids = self._faiss_index.search(np.asarray(q_vec, dtype="float32"), k)
                results = self._format_results(list(zip(ids[0].tolist(), scores[0].tolist())))
                mode_used = "local-faiss"
            except Exception as exc:
                logger.warning("FAISS local search failed (%s), falling back to TF-IDF.", exc)

        if results is None and self._active_mode == "hf-api-faiss" and self._faiss_index is not None:
            try:
                import numpy as np

                q_vec = np.asarray(self._hf_embed([query]), dtype="float32")
                norm = np.linalg.norm(q_vec, axis=1, keepdims=True)
                norm[norm == 0] = 1.0
                q_vec = q_vec / norm
                scores, ids = self._faiss_index.search(q_vec, k)
                results = self._format_results(list(zip(ids[0].tolist(), scores[0].tolist())))
                mode_used = "hf-api-faiss"
            except Exception as exc:
                logger.warning("HF API search failed (%s), falling back to TF-IDF.", exc)

        if results is None:
            results = self._search_tfidf(query, k)
            mode_used = "tfidf"

        RAG_RETRIEVAL_DURATION.observe(time.perf_counter() - t0)
        RAG_RETRIEVALS_TOTAL.labels(mode=mode_used).inc()
        if results:
            RAG_TOP_SCORE.set(float(results[0].get("score", 0.0)))
        return results

    def _search_tfidf(self, query: str, k: int) -> list[dict[str, Any]]:
        q_toks = _tokenize(query)
        if not q_toks:
            return self._format_results([(i, 0.0) for i in range(k)])
        q_tf = Counter(q_toks)
        total = max(len(q_toks), 1)
        q_vec = {tok: (cnt / total) * self._idf.get(tok, 1.0) for tok, cnt in q_tf.items()}
        norm = math.sqrt(sum(v * v for v in q_vec.values())) or 1.0
        q_vec = {tok: v / norm for tok, v in q_vec.items()}

        scored: list[tuple[int, float]] = []
        for idx, d_vec in enumerate(self._tfidf_vecs):
            dot = sum(val * d_vec.get(tok, 0.0) for tok, val in q_vec.items())
            if dot > 0:
                scored.append((idx, dot))
        scored.sort(key=lambda pair: pair[1], reverse=True)
        return self._format_results(scored[:k])

    def _format_results(self, pairs: list[tuple[int, float]]) -> list[dict[str, Any]]:
        results: list[dict[str, Any]] = []
        for idx, score in pairs:
            if idx < 0 or idx >= len(self.chunks):
                continue
            chunk = self.chunks[idx]
            excerpt = chunk.content.replace("\n", " ").strip()
            if len(excerpt) > 220:
                excerpt = excerpt[:217].rstrip() + "..."
            results.append(
                {
                    "source": chunk.source,
                    "section": chunk.section,
                    "score": round(float(score), 3),
                    "excerpt": excerpt,
                    "full_content": chunk.content,
                }
            )
        return results

    def list_guides(self) -> list[dict[str, str]]:
        """Structured overview for the Material Guides page (Feature #8 + #7)."""
        guide_defs = [
            ("plastic", "Plastic", "Resin codes #1–#7, clean vs oily plastics, soft pouches", "recyclable"),
            ("paper", "Paper & Cardboard", "Accepted paper, greasy pizza box rule, laminated cups", "recyclable"),
            ("metal", "Metal", "Aluminum cans, food tins, foil balling, sharp metal safety", "recyclable"),
            ("glass", "Glass", "Bottles & jars, ceramic/mirror exclusions, broken glass safety", "recyclable"),
            ("organic", "Organic Waste", "Kitchen scraps, garden waste, methane impact & odor tips", "biodegradable"),
            ("electronic", "E-Waste & Hazardous", "Batteries, bulbs, phones, expired medicines & safety rules", "electronic"),
        ]
        out: list[dict[str, str]] = []
        for key, title, summary, category in guide_defs:
            if self._guide_path(key).exists():
                out.append({"key": key, "title": title, "summary": summary, "category": category})
        return out

    def get_guide(self, material: str) -> dict[str, Any] | None:
        key = material.strip().lower()
        path = self._guide_path(key)
        if not path.exists():
            return None
        content = path.read_text(encoding="utf-8")
        sections: list[dict[str, str]] = []
        cur_title = key.title()
        cur_lines: list[str] = []
        for line in content.splitlines():
            if line.startswith("## "):
                body_text = "\n".join(cur_lines).strip()
                if body_text:
                    sections.append({"heading": cur_title, "body": body_text})
                cur_title = line[3:].strip()
                cur_lines = []
            elif line.startswith("# "):
                continue
            else:
                cur_lines.append(line)
        body_text = "\n".join(cur_lines).strip()
        if body_text:
            sections.append({"heading": cur_title, "body": body_text})
        return {
            "key": key,
            "source": path.relative_to(DOCS_DIR).as_posix(),
            "markdown": content,
            "sections": sections,
        }

    def _guide_path(self, key: str) -> Path:
        if key in ("electronic", "ewaste", "e-waste", "hazardous"):
            return DOCS_DIR / "ewaste_hazardous.md"
        return DOCS_DIR / "materials" / f"{key}.md"


rag_service = RAGService()
