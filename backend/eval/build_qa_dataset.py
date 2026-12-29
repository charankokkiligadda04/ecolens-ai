"""Build an extractive, provenance-grounded RAG question-answer benchmark.

Every QA pair is derived from the curated docs/ knowledge base. The answer is a
verbatim content unit from the source document and is checked again before it
is written, so no answer is invented. Each record records its source file,
section, organization, and URL.

This benchmark measures retrieval behaviour. It is an extractive set (questions
are generated from document text with a key-term hint), not a human-authored
paraphrase set. See docs/EVALUATION.md for the limitation.

Usage:
    python eval/build_qa_dataset.py
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
PROJECT_ROOT = BACKEND_DIR.parent
DOCS_DIR = PROJECT_ROOT / "docs"
OUT_PATH = Path(__file__).resolve().parent / "qa_dataset.json"

sys.path.insert(0, str(BACKEND_DIR))
from app.services.rag_service import _parse_frontmatter, _tokenize  # noqa: E402

MIN_WORDS = 4
MAX_WORDS = 60
TERMS_PER_UNIT = 2


def _clean(text: str) -> str:
    text = re.sub(r"^\s*(?:[-*]|\d+\.)\s+", "", text)
    text = re.sub(r"\*\*(.+?)\*\*", r"\1", text)
    text = re.sub(r"`(.+?)`", r"\1", text)
    text = re.sub(r"\[(.+?)\]\((.+?)\)", r"\1", text)
    return re.sub(r"\s+", " ", text).strip()


def _units_from_doc(path: Path) -> list[dict]:
    rel = path.relative_to(DOCS_DIR).as_posix()
    raw = path.read_text(encoding="utf-8")
    meta, body = _parse_frontmatter(raw)
    doc_title = meta.get("title") or path.stem.replace("_", " ").title()
    header = {
        "source": rel,
        "title": doc_title,
        "organization": meta.get("organization", ""),
        "url": meta.get("url", ""),
        "verified": meta.get("verified", "true").lower() == "true",
        "updated": meta.get("updated", ""),
    }
    units: list[dict] = []
    section = doc_title
    for line in body.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        if stripped.startswith("#"):
            heading = stripped.lstrip("#").strip()
            if heading:
                section = heading
            continue
        if stripped.startswith(("- ", "* ")) or re.match(r"^\d+\.\s", stripped):
            text = _clean(stripped)
            if MIN_WORDS <= len(text.split()) <= MAX_WORDS:
                units.append({"text": text, "section": section})
        else:
            text = _clean(stripped)
            # Split long prose paragraphs into sentences.
            for sent in re.split(r"(?<=[.!?])\s+", text):
                sent = sent.strip()
                if MIN_WORDS <= len(sent.split()) <= MAX_WORDS:
                    units.append({"text": sent, "section": section})
    return [{"header": header, **u} for u in units]


def _key_terms(text: str, section: str, limit: int = TERMS_PER_UNIT) -> list[str]:
    """Pick up to `limit` distinct content terms from the answer unit."""
    tokens = sorted(set(_tokenize(text)), key=lambda t: (len(t), t), reverse=True)
    terms: list[str] = []
    for tok in tokens:
        if tok != section.lower() and tok not in terms:
            terms.append(tok)
        if len(terms) >= limit:
            break
    return terms or [section]


def build_dataset() -> list[dict]:
    pairs: list[dict] = []
    for path in sorted(DOCS_DIR.rglob("*.md")):
        for unit in _units_from_doc(path):
            header = unit["header"]
            text = unit["text"]
            if len(_tokenize(text)) < 3:
                continue
            for term in _key_terms(text, unit["section"]):
                question = (
                    f"According to the {header['title']} guidance, what is said about "
                    f"'{term}' in the section '{unit['section']}'?"
                )
                pairs.append(
                    {
                        "id": len(pairs) + 1,
                        "question": question,
                        "answer": text,
                        "key_term": term,
                        "section": unit["section"],
                        "source": header["source"],
                        "title": header["title"],
                        "organization": header["organization"],
                        "url": header["url"],
                        "verified": header["verified"],
                        "updated": header["updated"],
                    }
                )
    # Verify every answer is a verbatim substring of its source file (after normalization).
    for pair in pairs:
        source_text = (DOCS_DIR / pair["source"]).read_text(encoding="utf-8")
        normalized_source = _clean(source_text.replace("\n", " "))
        normalized_answer = _clean(pair["answer"])
        pair["answer_verified"] = normalized_answer.lower() in normalized_source.lower()
    return pairs


def main() -> None:
    pairs = build_dataset()
    verified_count = sum(1 for p in pairs if p["answer_verified"])
    payload = {
        "name": "EcoLens AI extractive RAG benchmark",
        "description": (
            "Extractive QA pairs generated from the curated docs/ knowledge base. "
            "Answers are verbatim source units and verified against the source file."
        ),
        "generator": "backend/eval/build_qa_dataset.py",
        "total_pairs": len(pairs),
        "verified_pairs": verified_count,
        "sources": sorted({p["source"] for p in pairs}),
        "pairs": pairs,
    }
    OUT_PATH.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    print(
        json.dumps(
            {
                "output": str(OUT_PATH),
                "total_pairs": len(pairs),
                "verified_pairs": verified_count,
                "sources": len(payload["sources"]),
            }
        )
    )


if __name__ == "__main__":
    main()
