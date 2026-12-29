# RAG Retrieval Evaluation Report

Generated: 2026-12-29T10:40:59Z

## Setup

- Retrieval mode: `tfidf` (EMBEDDING_MODE setting: `tfidf`)
- Chunks indexed: 52
- QA pairs evaluated: 308 (extractive, verified against source docs)
- Benchmark: `backend/eval/qa_dataset.json` (built by `backend/eval/build_qa_dataset.py`)
- Scenario 1 `full_question`: the benchmark question with title and section hints.
- Scenario 2 `key_term_only`: `what is said about '<key_term>'` (title and section hints removed).

## Metrics — full_question (actual measured values)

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
| Retrieval latency mean (ms) | 1.135 |
| Retrieval latency p95 (ms) | 1.634 |

## Metrics — key_term_only (actual measured values)

| Metric | Value |
| :--- | ---: |
| Precision@1 | 0.6071 |
| Precision@3 | 0.2846 |
| Precision@5 | 0.1890 |
| Recall@1 | 0.6071 |
| Recall@3 | 0.8539 |
| Recall@5 | 0.9448 |
| MRR | 0.7369 |
| Hit@1 | 0.6071 |
| Answer faithfulness (top-1 context) | 0.6868 |
| Answer faithfulness (top-5 context) | 0.9714 |
| Retrieval latency mean (ms) | 0.382 |
| Retrieval latency p95 (ms) | 0.754 |

## Per-source results (full_question)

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

## Per-source results (key_term_only)

| Source | Pairs | Hit@1 | MRR | Faithfulness@5 |
| :--- | ---: | ---: | ---: | ---: |
| categories.md | 42 | 0.2857 | 0.5294 | 0.9192 |
| composting.md | 48 | 0.7083 | 0.7993 | 0.9772 |
| ewaste_hazardous.md | 36 | 0.5278 | 0.6773 | 0.9788 |
| materials/glass.md | 24 | 0.7500 | 0.8278 | 1.0000 |
| materials/metal.md | 22 | 0.7273 | 0.8144 | 0.9697 |
| materials/organic.md | 20 | 0.6000 | 0.7392 | 1.0000 |
| materials/paper.md | 26 | 0.6154 | 0.7353 | 1.0000 |
| materials/plastic.md | 40 | 0.5750 | 0.7029 | 0.9417 |
| reuse_ideas.md | 50 | 0.7400 | 0.8433 | 0.9889 |

## Method notes

- A retrieved chunk counts as relevant when at least 80% of the gold answer tokens appear in it.
- Precision@K divides relevant chunks in the top-K list by K; Recall@K divides by the number of relevant chunks accessible for that pair (usually 1).
- Answer faithfulness is a lexical proxy: the share of gold answer content tokens present in the retrieved context. It shows whether the answer can be grounded in retrieved text. It is not an LLM-judge score.
- The `full_question` scenario is easy because each question contains the document title and section name. The `key_term_only` scenario removes these hints and shows the drop in retrieval quality for ambiguous short queries.
- These numbers apply only to the retriever with the shown mode. Dense FAISS retrieval is enabled only when `faiss` and `sentence-transformers` are installed and `EMBEDDING_MODE=local`; otherwise lexical BM25 + TF-IDF retrieval is used.
