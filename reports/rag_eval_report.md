# RAG Retrieval Evaluation Report

Generated: 2026-12-29T09:36:35Z

## Setup

- Retrieval mode: `tfidf` (EMBEDDING_MODE setting: `tfidf`)
- Chunks indexed: 52
- QA pairs evaluated: 308 (extractive, verified against source docs)
- Benchmark: `backend/eval/qa_dataset.json` (built by `backend/eval/build_qa_dataset.py`)

## Metrics (actual measured values)

| Metric | Value |
| :--- | ---: |
| Precision@1 | 0.9513 |
| Precision@3 | 0.3333 |
| Precision@5 | 0.2000 |
| Recall@1 | 0.9513 |
| Recall@3 | 1.0000 |
| Recall@5 | 1.0000 |
| MRR | 0.9756 |
| Hit@1 | 0.9513 |
| Answer faithfulness (top-1 context) | 0.9630 |
| Answer faithfulness (top-5 context) | 1.0000 |
| Retrieval latency mean (ms) | 2.810 |
| Retrieval latency p95 (ms) | 4.705 |

## Per-source results

| Source | Pairs | Hit@1 | MRR | Faithfulness@5 |
| :--- | ---: | ---: | ---: | ---: |
| categories.md | 42 | 0.8095 | 0.9048 | 1.0000 |
| composting.md | 48 | 1.0000 | 1.0000 | 1.0000 |
| ewaste_hazardous.md | 36 | 1.0000 | 1.0000 | 1.0000 |
| materials/glass.md | 24 | 1.0000 | 1.0000 | 1.0000 |
| materials/metal.md | 22 | 1.0000 | 1.0000 | 1.0000 |
| materials/organic.md | 20 | 1.0000 | 1.0000 | 1.0000 |
| materials/paper.md | 26 | 0.7308 | 0.8654 | 1.0000 |
| materials/plastic.md | 40 | 1.0000 | 1.0000 | 1.0000 |
| reuse_ideas.md | 50 | 1.0000 | 1.0000 | 1.0000 |

## Method notes

- A retrieved chunk counts as relevant when at least 80% of the gold answer tokens appear in it.
- Precision@K divides relevant chunks in the top-K list by K; Recall@K divides by the number of relevant chunks accessible for that pair (usually 1).
- Answer faithfulness is a lexical proxy: the share of gold answer content tokens present in the retrieved context. It shows whether the answer can be grounded in retrieved text. It is not an LLM-judge score.
- These numbers apply only to the retriever with the shown mode. Dense FAISS retrieval is enabled only when `faiss` and `sentence-transformers` are installed and `EMBEDDING_MODE=local`; otherwise lexical BM25 + TF-IDF retrieval is used.
