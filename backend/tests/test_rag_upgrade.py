import json
from pathlib import Path

from app.services.rag_service import RAGService, expand_query, rag_service

BACKEND_DIR = Path(__file__).resolve().parent.parent


def test_rag_results_carry_provenance_metadata():
    results = rag_service.search("greasy pizza box cardboard")
    assert results
    top = results[0]
    assert top["chunk_id"]
    assert top["source"].endswith(".md")
    assert top["title"]
    assert top["url"].startswith("http")
    assert top["verified"] is True
    assert top["retrieval_mode"] in ("hybrid-rrf", "lexical-bm25")


def test_multilingual_query_expansion_and_retrieval():
    expanded = expand_query("ప్లాస్టిక్ బాటిల్")
    assert "plastic" in expanded and "bottle" in expanded
    for native in ("प्लास्टिक", "பிளாஸ்டிக்", "ಪ್ಲಾಸ್ಟಿಕ್"):
        assert "plastic" in expand_query(native)

    results = rag_service.search("ప్లాస్టిక్ బాటిల్ రీసైకిల్", language="te")
    assert results
    combined = " ".join(r["full_content"].lower() for r in results)
    assert "plastic" in combined or "pet" in combined
    assert results[0].get("language") == "te"


def test_guides_have_provenance_without_frontmatter_leak(client):
    plastic = client.get("/api/guides/plastic")
    assert plastic.status_code == 200
    body = plastic.json()
    assert "---" not in body["markdown"][:20]
    assert body["provenance"]["verified"] is True
    assert body["provenance"]["organization"]
    assert body["provenance"]["url"].startswith("http")
    assert len(body["sections"]) >= 2


def test_rrf_fuse_and_rerank_prefer_relevant_chunk():
    svc = RAGService()
    svc.initialize()
    fused = svc._rrf_fuse([[(0, 0.9), (1, 0.5)], [(1, 0.8), (2, 0.3)]])
    assert fused[1] > fused[0] and fused[1] > fused[2]

    ranked = svc._rerank("composting greens browns ratio", fused, top_k=2)
    assert len(ranked) <= 2
    idx_of_compost = next(
        i for i, c in enumerate(svc.chunks) if "composting" in c.source and "greens" in c.content.lower()
    )
    # The reranker should score the composting chunk well in a larger candidate set.
    broad = {i: 1.0 for i in range(len(svc.chunks))}
    top_indices = [i for i, _ in svc._rerank("composting greens browns ratio", broad, top_k=3)]
    assert idx_of_compost in top_indices


def test_qa_benchmark_has_at_least_200_verified_pairs():
    dataset_path = BACKEND_DIR / "eval" / "qa_dataset.json"
    assert dataset_path.exists(), "Run eval/build_qa_dataset.py"
    data = json.loads(dataset_path.read_text(encoding="utf-8"))
    assert data["total_pairs"] >= 200
    assert data["verified_pairs"] == data["total_pairs"]
    assert all(p["answer_verified"] for p in data["pairs"])
    assert all(p["source"] and p["section"] and p["url"] for p in data["pairs"])
