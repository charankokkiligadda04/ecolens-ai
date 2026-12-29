# EcoLens AI — Research Methodology

## Vision pipeline

1. **Input validation** — allowlisted MIME type, magic-byte signature check, size limit.
2. **Image quality** — blur (Laplacian variance), brightness, contrast, resolution, corrupt-file check.
3. **Detection and segmentation** — optional local YOLO (`YOLO_MODEL_PATH`) plus optional Roboflow Serverless instance segmentation. Outputs use the same schema.
4. **Hybrid fusion** — sort by confidence, suppress overlapping boxes by IoU (0.45 default), align polygons to boxes, drop degenerate masks.
5. **VLM verification** — a vision-language model detects items in mixed piles, relabels noisy detector boxes from pixels, and requests a retake for non-waste or unclear photos.
6. **RAG grounding** — curated rules are retrieved with hybrid lexical/dense search and passed into the classification prompt.
7. **Deterministic safety rules** — fixed keyword rules force e-waste and hazardous categories and block common misclassifications (for example chips wrappers, styrofoam, greasy pizza boxes).
8. **Uncertainty** — confidence is optionally temperature-calibrated, then mapped to `uncertainty = 1 - confidence`, a confidence level (`high >= 0.80`, `medium >= 0.60`, `low < 0.60`), and an unknown/review flag below 0.45.

## RAG pipeline

- **Knowledge base**: 9 curated Markdown documents in `docs/` with provenance frontmatter (title, organization, URL, verified, updated, tags).
- **Chunking**: split by heading, then paragraph windows up to 750 characters with 120-character overlap; section heading is prefixed to each chunk; stable chunk IDs. Current index: 52 chunks.
- **Lexical retrieval**: pure-Python BM25 (k1=1.5, b=0.75) blended with TF-IDF cosine.
- **Dense retrieval**: `sentence-transformers/all-MiniLM-L6-v2` + FAISS inner product when installed (`EMBEDDING_MODE=local`), or HuggingFace Inference API (`hf_api`).
- **Fusion**: Reciprocal Rank Fusion (k=60) over dense and lexical rankings.
- **Reranking**: query-token overlap, section match, provenance bonus, and MMR-lite duplicate suppression inside the same section.
- **Multilingual retrieval**: a curated glossary expands Telugu, Hindi, Tamil, and Kannada waste terms into English query tokens.
- **Hallucination safeguards**: the chat prompt requires grounding in retrieved chunks, states uncertainty about local rules, and refuses off-topic questions. Sources (including URL and organization when present) are returned with answers.

## Evaluation design

### RAG benchmark

`backend/eval/build_qa_dataset.py` builds an extractive benchmark from the
curated docs. Each answer is a verbatim source unit and is verified against its
source file. `backend/eval/evaluate_rag.py` measures Precision@K, Recall@K, MRR,
Hit@1, answer faithfulness (lexical grounding proxy), and latency.

Two scenarios are measured on the same 308 pairs:
- `full_question`: the generated question, which contains title and section hints (easy).
- `key_term_only`: `what is said about '<key_term>'` without title/section hints (harder).

Measured results (lexical BM25 + TF-IDF mode):

| Scenario | Hit@1 | MRR | Recall@3 | Recall@5 | Faithfulness@5 |
| :--- | ---: | ---: | ---: | ---: | ---: |
| full_question | 0.9513 | 0.9756 | 1.0000 | 1.0000 | 1.0000 |
| key_term_only | 0.6071 | 0.7369 | 0.8539 | 0.9448 | 0.9714 |

Limitation: questions are generated from the documents. The drop in the
`key_term_only` scenario shows that retrieval quality depends on hints in the
question. This is not a human-written paraphrase benchmark, and faithfulness
is a lexical proxy, not an LLM-judge score.

### Object detection benchmark

`backend/ml/metrics.py` implements greedy IoU matching, per-class AP,
mAP@0.5, mAP@0.5:0.95, precision/recall/F1, confusion matrix, and latency
statistics. `ml.dataset.split_dataset` groups near-duplicate images so they
never cross train/val/test. `ml.benchmark` compares two systems on one test set.
`ml.taco_dataset` builds a reproducible 5-class subset of TACO.

Measured CPU baseline (YOLO11n, 8 epochs, 320px, 97 TACO-derived images,
68/15/14 split, 14 test images): precision 0.1157, recall 0.3415, F1 0.1728,
mAP@0.5 0.0589, mAP@0.5:0.95 0.0462, warm latency mean 118.5 ms, p95 162.3 ms.
Per-class results and confusion counts are in `documentation/EVALUATION.md`.

Limitation: the baseline uses a very small subset (68 training images) and
three rare classes have only 1–3 test boxes. The scores are a reproducibility
baseline, not a production claim. The production Roboflow + VLM + RAG path was
not measured on a shared labelled test set.

### Load testing

`backend/scripts/load_test.py` runs controlled concurrency tests against a
local server. Results in `reports/load_test_report.md` apply only to the test
machine and non-AI endpoints.
