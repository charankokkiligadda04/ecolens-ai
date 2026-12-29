"""RAG Knowledge Base & Retrieval Service.

Features:
- Markdown docs with provenance frontmatter (title, organization, url, verified, updated).
- Semantic-ish section + paragraph chunking with character overlap and heading context.
- Dense retrieval: sentence-transformers/all-MiniLM-L6-v2 + FAISS (local or HF API).
- Lexical retrieval: pure-Python BM25 (always available, used as fallback).
- Hybrid fusion with Reciprocal Rank Fusion (RRF).
- Deterministic reranking (query overlap, section match, provenance) with MMR diversity.
- Multilingual query expansion using an Indic waste-term glossary.
"""

from __future__ import annotations

import logging
import math
import re
import time
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import httpx

from app.config import DATA_DIR, DOCS_DIR, settings
from app.metrics import RAG_RETRIEVAL_DURATION, RAG_RETRIEVALS_TOTAL, RAG_TOP_SCORE

logger = logging.getLogger(__name__)

# ASCII/Latin words plus Indic script runs (Indic combining vowel marks are not \w).
_WORD_RE = re.compile(r"[A-Za-z0-9]+|[\u0900-\u0D7F]+", re.UNICODE)
_STOPWORDS = {
    "the", "and", "for", "with", "that", "this", "from", "are", "was", "were",
    "have", "has", "not", "but", "can", "into", "your", "you", "they", "them",
    "their", "what", "how", "why", "when", "where", "which", "who", "put", "use",
    "all", "any", "one", "two", "more", "most", "out", "off", "over", "under",
    "does", "should", "about", "than", "then", "there", "its", "it", "is", "be",
    "if", "or", "on", "in", "to", "of", "a", "an", "as", "by", "at", "do",
}

# Waste-term glossary used to expand queries written in Indian languages.
# Values are English BM25 tokens added to the query. This is a lightweight
# expansion aid, not a full translation model.
MULTILINGUAL_GLOSSARY: dict[str, list[str]] = {
    # Telugu
    "ప్లాస్టిక్": ["plastic"], "సీసా": ["bottle"], "బాటిల్": ["bottle"],
    "బ్యాటరీ": ["battery"], "కాగితం": ["paper"], "గాజు": ["glass"],
    "లోహం": ["metal"], "ఆహార": ["food", "organic"], "చెత్త": ["waste", "garbage"],
    "కంపోస్ట్": ["compost"], "డబ్బా": ["bin"], "రీసైకిల్": ["recycle"],
    "పండ్ల": ["fruit"], "కూరగాయ": ["vegetable"], "బల్బ్": ["bulb"],
    "ఔషధం": ["medicine"], "ప్రమాదకర": ["hazardous"],
    # Hindi
    "प्लास्टिक": ["plastic"], "बोतल": ["bottle"], "बैटरी": ["battery"],
    "कागज": ["paper"], "कांच": ["glass"], "धातु": ["metal"],
    "भोजन": ["food", "organic"], "कचरा": ["waste", "garbage"],
    "खाद": ["compost"], "डिब्बा": ["bin"], "रीसाइकिल": ["recycle"],
    "फल": ["fruit"], "सब्जी": ["vegetable"], "बल्ब": ["bulb"],
    "दवा": ["medicine"], "खतरनाक": ["hazardous"],
    # Tamil
    "பிளாஸ்டிக்": ["plastic"], "பாட்டில்": ["bottle"], "பேட்டரி": ["battery"],
    "காகிதம்": ["paper"], "கண்ணாடி": ["glass"], "உலோகம்": ["metal"],
    "உணவு": ["food", "organic"], "கழிவு": ["waste"], "உரம்": ["compost"],
    "தொட்டி": ["bin"], "மறுசுழற்சி": ["recycle"], "பழம்": ["fruit"],
    "காய்கறி": ["vegetable"], "விளக்கு": ["bulb"], "மருந்து": ["medicine"],
    # Kannada
    "ಪ್ಲಾಸ್ಟಿಕ್": ["plastic"], "ಬಾಟಲಿ": ["bottle"], "ಬ್ಯಾಟರಿ": ["battery"],
    "ಕಾಗದ": ["paper"], "ಗಾಜು": ["glass"], "ಲೋಹ": ["metal"],
    "ಆಹಾರ": ["food", "organic"], "ಕಸ": ["waste"], "ಕಾಂಪೋಸ್ಟ್": ["compost"],
    "ಬುಟ್ಟಿ": ["bin"], "ಮರುಬಳಕೆ": ["recycle"], "ಹಣ್ಣು": ["fruit"],
    "ತರಕಾರಿ": ["vegetable"], "ಬಲ್ಬ್": ["bulb"], "ಔಷಧ": ["medicine"],
}


def _tokenize(text: str) -> list[str]:
    tokens: list[str] = []
    for tok in _WORD_RE.findall((text or "").lower()):
        if len(tok) < 2 and tok.isascii():
            continue
        if tok in _STOPWORDS:
            continue
        tokens.append(tok)
    return tokens


def expand_query(query: str) -> str:
    """Append English gloss tokens for Indian-language waste terms in the query."""
    if not query:
        return query
    extras: list[str] = []
    for token in _WORD_RE.findall(query):
        for eng in MULTILINGUAL_GLOSSARY.get(token, []):
            if eng not in extras:
                extras.append(eng)
    if not extras:
        return query
    return f"{query} {' '.join(extras)}"


@dataclass
class Chunk:
    source: str
    section: str
    content: str
    chunk_id: str = ""
    title: str = ""
    organization: str = ""
    url: str = ""
    verified: bool = False
    updated: str = ""
    tags: list[str] = field(default_factory=list)


def _parse_frontmatter(raw: str) -> tuple[dict[str, str], str]:
    """Parse a simple `--- key: value ---` block at the top of a Markdown file."""
    if not raw.startswith("---"):
        return {}, raw
    lines = raw.splitlines()
    if not lines or lines[0].strip() != "---":
        return {}, raw
    meta: dict[str, str] = {}
    end_idx = None
    for idx in range(1, len(lines)):
        line = lines[idx].strip()
        if line == "---":
            end_idx = idx
            break
        if ":" in line:
            key, val = line.split(":", 1)
            meta[key.strip().lower()] = val.strip()
    if end_idx is None:
        return {}, raw
    body = "\n".join(lines[end_idx + 1 :]).lstrip("\n")
    return meta, body


def strip_frontmatter(raw: str) -> str:
    _, body = _parse_frontmatter(raw)
    return body


def _split_text_with_overlap(text: str, max_chars: int = 750, overlap: int = 120) -> list[str]:
    """Split text on paragraph boundaries with a small trailing overlap."""
    paras = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    if not paras:
        return []
    chunks: list[str] = []
    current: list[str] = []
    current_len = 0
    for para in paras:
        add_len = len(para) + (2 if current else 0)
        if current and current_len + add_len > max_chars:
            chunks.append("\n\n".join(current))
            # Carry the tail of the previous chunk for context overlap.
            tail: list[str] = []
            tail_len = 0
            for prev in reversed(current):
                if tail_len + len(prev) > overlap:
                    break
                tail.insert(0, prev)
                tail_len += len(prev) + 2
            current = tail
            current_len = sum(len(p) + 2 for p in current)
        if len(para) > max_chars:
            # Hard split very long paragraphs.
            for start in range(0, len(para), max_chars - overlap):
                piece = para[start : start + max_chars].strip()
                if piece:
                    chunks.append(piece)
            current = []
            current_len = 0
            continue
        current.append(para)
        current_len += add_len
    if current:
        chunks.append("\n\n".join(current))
    return chunks


def _chunk_markdown(path: Path, max_chars: int = 750, overlap: int = 120) -> list[Chunk]:
    rel = path.relative_to(DOCS_DIR).as_posix()
    raw = path.read_text(encoding="utf-8")
    meta, body = _parse_frontmatter(raw)
    tags = [t.strip() for t in meta.get("tags", "").strip("[]").split(",") if t.strip()]
    title = meta.get("title") or path.stem.replace("_", " ").title()
    verified = meta.get("verified", "").strip().lower() in ("true", "yes", "1")

    doc_section = path.stem.replace("_", " ").title()
    current_section = doc_section
    blocks: list[tuple[str, str]] = []
    buffer: list[str] = []

    def flush() -> None:
        text = "\n".join(buffer).strip()
        if text:
            blocks.append((current_section, text))
        buffer.clear()

    for line in body.splitlines():
        if line.startswith("#"):
            flush()
            heading = line.lstrip("#").strip()
            if line.startswith("## ") and heading:
                current_section = heading
            elif line.startswith("# ") and heading:
                current_section = heading if not blocks else current_section
            elif heading:
                current_section = heading
        else:
            buffer.append(line)
    flush()

    chunks: list[Chunk] = []
    local_idx = 0
    for section, text in blocks:
        for piece in _split_text_with_overlap(text, max_chars=max_chars, overlap=overlap):
            content = f"{section}\n{piece}" if section and not piece.startswith(section) else piece
            chunks.append(
                Chunk(
                    source=rel,
                    section=section,
                    content=content,
                    chunk_id=f"{rel}#{local_idx}",
                    title=title,
                    organization=meta.get("organization", ""),
                    url=meta.get("url", ""),
                    verified=verified,
                    updated=meta.get("updated", ""),
                    tags=tags,
                )
            )
            local_idx += 1
    return chunks


class BM25Index:
    """Small pure-Python BM25 index over chunk tokens."""

    def __init__(self, k1: float = 1.5, b: float = 0.75) -> None:
        self.k1 = k1
        self.b = b
        self.doc_tokens: list[list[str]] = []
        self.doc_freqs: list[Counter[str]] = []
        self.idf: dict[str, float] = {}
        self.avgdl = 1.0

    def build(self, texts: list[str]) -> None:
        self.doc_tokens = [_tokenize(t) for t in texts]
        self.doc_freqs = [Counter(toks) for toks in self.doc_tokens]
        n = max(len(self.doc_tokens), 1)
        df: Counter[str] = Counter()
        for freq in self.doc_freqs:
            for tok in freq:
                df[tok] += 1
        self.idf = {
            tok: math.log(1.0 + (n - freq + 0.5) / (freq + 0.5)) for tok, freq in df.items()
        }
        self.avgdl = sum(len(t) for t in self.doc_tokens) / n if n else 1.0

    def scores(self, query: str) -> list[float]:
        q_tokens = _tokenize(query)
        out: list[float] = []
        if not q_tokens:
            return [0.0 for _ in self.doc_tokens]
        for tokens, freq in zip(self.doc_tokens, self.doc_freqs):
            dl = len(tokens) or 1
            score = 0.0
            for tok in q_tokens:
                tf = freq.get(tok, 0)
                if tf <= 0:
                    continue
                idf = self.idf.get(tok, 0.0)
                denom = tf + self.k1 * (1 - self.b + self.b * dl / self.avgdl)
                score += idf * (tf * (self.k1 + 1)) / denom
            out.append(score)
        return out


class RAGService:
    """Indexes Markdown waste-management docs and retrieves grounded chunks."""

    def __init__(self) -> None:
        self.chunks: list[Chunk] = []
        self._active_mode: str = "tfidf"
        self._st_model: Any = None
        self._faiss_index: Any = None
        self._idf: dict[str, float] = {}
        self._tfidf_vecs: list[dict[str, float]] = []
        self._bm25 = BM25Index()
        self._initialized = False

    def initialize(self) -> None:
        if self._initialized:
            return
        self.chunks = self._load_docs()
        self._build_tfidf_index()
        self._bm25.build([f"{c.section} {c.title} {c.content}" for c in self.chunks])
        mode = settings.embedding_mode

        if mode == "local":
            if self._try_init_local_faiss():
                self._active_mode = "local-faiss+bm25-hybrid"
            else:
                logger.warning(
                    "Falling back from 'local' FAISS mode to lightweight 'bm25+tfidf' retrieval."
                )
                self._active_mode = "tfidf"
        elif mode == "hf_api" and settings.hf_api_token:
            if self._try_init_hf_api_faiss():
                self._active_mode = "hf-api-faiss+bm25-hybrid"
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

    # Only these curated knowledge files enter the RAG index. Project docs
    # (architecture, API, reports) must not leak into user answers.
    KNOWLEDGE_FILES = {
        "categories.md",
        "composting.md",
        "ewaste_hazardous.md",
        "reuse_ideas.md",
        "materials/glass.md",
        "materials/metal.md",
        "materials/organic.md",
        "materials/paper.md",
        "materials/plastic.md",
    }

    def _load_docs(self) -> list[Chunk]:
        if not DOCS_DIR.exists():
            logger.warning("Docs directory not found at %s", DOCS_DIR)
            return []
        loaded: list[Chunk] = []
        for md_file in sorted(DOCS_DIR.rglob("*.md")):
            rel = md_file.relative_to(DOCS_DIR).as_posix()
            if rel not in self.KNOWLEDGE_FILES:
                continue
            loaded.extend(_chunk_markdown(md_file))
        return loaded

    def _build_tfidf_index(self) -> None:
        doc_tokens = [_tokenize(f"{c.section} {c.title} {c.content}") for c in self.chunks]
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

    # --- Retrieval ---

    def _dense_ranking(self, query: str, pool: int) -> list[tuple[int, float]]:
        if self._active_mode.startswith("local") and self._st_model is not None and self._faiss_index is not None:
            try:
                import numpy as np

                q_vec = self._st_model.encode([query], normalize_embeddings=True)
                scores, ids = self._faiss_index.search(np.asarray(q_vec, dtype="float32"), pool)
                return [
                    (int(i), float(s))
                    for i, s in zip(ids[0].tolist(), scores[0].tolist())
                    if 0 <= int(i) < len(self.chunks)
                ]
            except Exception as exc:
                logger.warning("FAISS local search failed (%s), falling back to lexical.", exc)
        if self._active_mode.startswith("hf-api") and self._faiss_index is not None:
            try:
                import numpy as np

                q_vec = np.asarray(self._hf_embed([query]), dtype="float32")
                norm = np.linalg.norm(q_vec, axis=1, keepdims=True)
                norm[norm == 0] = 1.0
                q_vec = q_vec / norm
                scores, ids = self._faiss_index.search(q_vec, pool)
                return [
                    (int(i), float(s))
                    for i, s in zip(ids[0].tolist(), scores[0].tolist())
                    if 0 <= int(i) < len(self.chunks)
                ]
            except Exception as exc:
                logger.warning("HF API search failed (%s), falling back to lexical.", exc)
        return []

    def _lexical_ranking(self, query: str, pool: int) -> list[tuple[int, float]]:
        """BM25 blended with TF-IDF cosine (both pure Python)."""
        bm25_scores = self._bm25.scores(query)
        max_bm25 = max(bm25_scores) if bm25_scores else 0.0
        q_toks = _tokenize(query)
        tfidf_scores = [0.0] * len(self.chunks)
        if q_toks:
            q_tf = Counter(q_toks)
            total = max(len(q_toks), 1)
            q_vec = {tok: (cnt / total) * self._idf.get(tok, 1.0) for tok, cnt in q_tf.items()}
            norm = math.sqrt(sum(v * v for v in q_vec.values())) or 1.0
            q_vec = {tok: v / norm for tok, v in q_vec.items()}
            for idx, d_vec in enumerate(self._tfidf_vecs):
                tfidf_scores[idx] = sum(val * d_vec.get(tok, 0.0) for tok, val in q_vec.items())
        max_tfidf = max(tfidf_scores) if tfidf_scores else 0.0
        scored: list[tuple[int, float]] = []
        for idx in range(len(self.chunks)):
            bm = (bm25_scores[idx] / max_bm25) if max_bm25 > 0 else 0.0
            tf = (tfidf_scores[idx] / max_tfidf) if max_tfidf > 0 else 0.0
            blended = 0.75 * bm + 0.25 * tf
            if blended > 0:
                scored.append((idx, blended))
        scored.sort(key=lambda pair: pair[1], reverse=True)
        return scored[:pool]

    def _rrf_fuse(
        self,
        rankings: list[list[tuple[int, float]]],
        k: int = 60,
    ) -> dict[int, float]:
        fused: dict[int, float] = {}
        for ranking in rankings:
            for rank, (idx, _score) in enumerate(ranking, start=1):
                fused[idx] = fused.get(idx, 0.0) + 1.0 / (k + rank)
        return fused

    def _rerank(
        self,
        query: str,
        fused: dict[int, float],
        top_k: int,
    ) -> list[tuple[int, float]]:
        """Score candidates by fusion score, lexical overlap, section match, provenance."""
        q_tokens = set(_tokenize(query))
        q_low = query.lower()
        if not fused:
            return []
        max_fused = max(fused.values()) or 1.0

        scored: list[tuple[int, float]] = []
        for idx, fused_score in fused.items():
            if idx < 0 or idx >= len(self.chunks):
                continue
            chunk = self.chunks[idx]
            c_tokens = set(_tokenize(f"{chunk.section} {chunk.content}"))
            overlap = (len(q_tokens & c_tokens) / len(q_tokens)) if q_tokens else 0.0
            section_hit = 1.0 if (chunk.section and chunk.section.lower() in q_low) else 0.0
            provenance_bonus = 0.04 if chunk.verified else 0.0
            score = (
                0.55 * (fused_score / max_fused)
                + 0.30 * overlap
                + 0.11 * section_hit
                + provenance_bonus
            )
            scored.append((idx, score))
        scored.sort(key=lambda pair: pair[1], reverse=True)

        # MMR-lite: reduce near-duplicate chunks from the same section.
        selected: list[tuple[int, float]] = []
        for idx, score in scored:
            if len(selected) >= top_k:
                break
            c = self.chunks[idx]
            c_tokens = set(_tokenize(c.content))
            too_similar = False
            for prev_idx, _ in selected:
                if self.chunks[prev_idx].section != c.section:
                    continue
                p_tokens = set(_tokenize(self.chunks[prev_idx].content))
                if p_tokens and c_tokens:
                    jacc = len(c_tokens & p_tokens) / max(1, len(c_tokens | p_tokens))
                    if jacc > 0.6:
                        too_similar = True
                        break
            if not too_similar:
                selected.append((idx, score))
        if len(selected) < top_k:
            chosen = {i for i, _ in selected}
            for idx, score in scored:
                if len(selected) >= top_k:
                    break
                if idx not in chosen:
                    selected.append((idx, score))
        return selected

    def search(
        self, query: str, top_k: int | None = None, language: str | None = None
    ) -> list[dict[str, Any]]:
        if not self._initialized:
            self.initialize()
        if not self.chunks or not (query or "").strip():
            return []
        t0 = time.perf_counter()
        k = min(top_k or settings.rag_top_k, len(self.chunks))
        pool = min(len(self.chunks), max(12, k * 4))
        expanded = expand_query(query)

        lexical = self._lexical_ranking(expanded, pool)
        dense = self._dense_ranking(expanded, pool)
        if dense:
            fused = self._rrf_fuse([dense, lexical])
            mode_used = "hybrid-rrf"
        else:
            fused = {idx: score for idx, score in lexical}
            mode_used = "lexical-bm25"

        ranked = self._rerank(expanded, fused, k)
        results = self._format_results(ranked, mode_used)
        if language:
            for r in results:
                r["language"] = language

        RAG_RETRIEVAL_DURATION.observe(time.perf_counter() - t0)
        RAG_RETRIEVALS_TOTAL.labels(mode=mode_used).inc()
        if results:
            RAG_TOP_SCORE.set(float(results[0].get("score", 0.0)))
        return results

    def _format_results(
        self, pairs: list[tuple[int, float]], mode_used: str = "lexical-bm25"
    ) -> list[dict[str, Any]]:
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
                    "chunk_id": chunk.chunk_id,
                    "source": chunk.source,
                    "section": chunk.section,
                    "score": round(float(score), 3),
                    "excerpt": excerpt,
                    "full_content": chunk.content,
                    "title": chunk.title,
                    "organization": chunk.organization,
                    "url": chunk.url,
                    "verified": chunk.verified,
                    "updated": chunk.updated,
                    "tags": chunk.tags,
                    "retrieval_mode": mode_used,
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
        raw = path.read_text(encoding="utf-8")
        meta, content = _parse_frontmatter(raw)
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
            "provenance": {
                "title": meta.get("title", ""),
                "organization": meta.get("organization", ""),
                "url": meta.get("url", ""),
                "verified": meta.get("verified", "").lower() == "true",
                "updated": meta.get("updated", ""),
            },
            "sections": sections,
        }

    def _guide_path(self, key: str) -> Path:
        if key in ("electronic", "ewaste", "e-waste", "hazardous"):
            return DOCS_DIR / "ewaste_hazardous.md"
        return DOCS_DIR / "materials" / f"{key}.md"


rag_service = RAGService()
