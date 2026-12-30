"""Evaluate the RAG retriever on the verified QA benchmark.

Two query scenarios are measured from the same 308 verified QA pairs:
1. full_question: the benchmark question (contains document title, section name,
   and key term). This is an easy scenario that measures retrieval of known
   curated content.
2. key_term_only: `what is said about '<key_term>'` with title and section
   hints removed. This is a harder scenario that checks how much the retrieval
   depends on hints inside the question.

Metrics (all computed from real retrieval results):
- Precision@K: fraction of top-K retrieved chunks that contain the gold answer.
- Recall@K: fraction of gold-relevant chunks (answer-bearing) found in top-K.
- MRR: reciprocal rank of the first relevant chunk.
- Answer faithfulness (retrieval-grounded): fraction of gold answer content
  tokens present in the retrieved top-K context. This measures whether the
  answer can be grounded in retrieved text; it is a lexical proxy, not an LLM
  judge score.
- Retrieval latency: mean and p95 in milliseconds.

Outputs: reports/rag_eval_report.json and reports/rag_eval_report.md
"""

from __future__ import annotations

import json
import os
import statistics
import sys
import time
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
PROJECT_ROOT = BACKEND_DIR.parent
REPORTS_DIR = PROJECT_ROOT / "reports"
DATASET_PATH = Path(__file__).resolve().parent / "qa_dataset.json"

sys.path.insert(0, str(BACKEND_DIR))
os.environ.setdefault("EMBEDDING_MODE", os.environ.get("EVAL_EMBEDDING_MODE", "tfidf"))
os.environ.setdefault("MONGODB_URI", "")

from app.services.rag_service import _tokenize, rag_service  # noqa: E402

KS = (1, 3, 5)
SCENARIOS = ("full_question", "key_term_only")


def _answer_tokens(answer: str) -> set[str]:
    return set(_tokenize(answer))


def _is_relevant(chunk_content: str, answer_tokens: set[str]) -> bool:
    if not answer_tokens:
        return False
    chunk_tokens = set(_tokenize(chunk_content))
    covered = len(answer_tokens & chunk_tokens) / len(answer_tokens)
    return covered >= 0.8


def _faithfulness(context_text: str, answer_tokens: set[str]) -> float:
    if not answer_tokens:
        return 0.0
    context_tokens = set(_tokenize(context_text))
    return len(answer_tokens & context_tokens) / len(answer_tokens)


def _query_for(scenario: str, pair: dict) -> str:
    if scenario == "full_question":
        return pair["question"]
    if scenario == "key_term_only":
        return f"what is said about '{pair['key_term']}'"
    raise ValueError(f"Unknown scenario: {scenario}")


def _run_scenario(pairs: list[dict], chunk_texts: list[str], scenario: str, max_k: int = 5) -> dict:
    metric_values: dict[str, list[float]] = {}
    for k in KS:
        metric_values[f"precision@{k}"] = []
        metric_values[f"recall@{k}"] = []
    hits_at_1 = 0
    reciprocal_ranks: list[float] = []
    faithfulness_top: list[float] = []
    faithfulness_all: list[float] = []
    latencies_ms: list[float] = []
    per_source: dict[str, dict[str, float]] = {}

    for pair in pairs:
        answer_tokens = _answer_tokens(pair["answer"])
        relevant_idx = {
            i for i, text in enumerate(chunk_texts) if _is_relevant(text, answer_tokens)
        }
        if not relevant_idx:
            # Fall back to source+section match if every relevant chunk was dropped.
            relevant_idx = {
                i
                for i, c in enumerate(rag_service.chunks)
                if c.source == pair["source"] and c.section == pair["section"]
            }
        t0 = time.perf_counter()
        results = rag_service.search(_query_for(scenario, pair), top_k=max_k)
        latencies_ms.append((time.perf_counter() - t0) * 1000.0)

        ranked_idx = []
        for res in results:
            match = next(
                (
                    i
                    for i, c in enumerate(rag_service.chunks)
                    if c.source == res["source"]
                    and c.section == res["section"]
                    and c.content == res["full_content"]
                ),
                None,
            )
            if match is not None:
                ranked_idx.append(match)

        for k in KS:
            top = ranked_idx[:k]
            rel_in_top = sum(1 for i in top if i in relevant_idx)
            precision = rel_in_top / k if k else 0.0
            recall = rel_in_top / min(len(relevant_idx), k) if relevant_idx else 0.0
            metric_values[f"precision@{k}"].append(precision)
            metric_values[f"recall@{k}"].append(recall)

        first_rank = next(
            (r + 1 for r, i in enumerate(ranked_idx[:max_k]) if i in relevant_idx), None
        )
        reciprocal_ranks.append(1.0 / first_rank if first_rank else 0.0)
        if first_rank == 1:
            hits_at_1 += 1

        top_context = " ".join(res["full_content"] for res in results)
        faithfulness_top.append(
            _faithfulness(results[0]["full_content"], answer_tokens) if results else 0.0
        )
        faithfulness_all.append(_faithfulness(top_context, answer_tokens))

        source_bucket = per_source.setdefault(
            pair["source"],
            {
                "count": 0.0,
                "hit@1": 0.0,
                "reciprocal_rank_sum": 0.0,
                "faithfulness_sum": 0.0,
            },
        )
        source_bucket["count"] += 1
        source_bucket["hit@1"] += 1.0 if first_rank == 1 else 0.0
        source_bucket["reciprocal_rank_sum"] += reciprocal_ranks[-1]
        source_bucket["faithfulness_sum"] += faithfulness_all[-1]

    def mean(values: list[float]) -> float:
        return round(statistics.fmean(values), 4) if values else 0.0

    return {
        "scenario": scenario,
        "metrics": {k: mean(v) for k, v in metric_values.items()},
        "mrr": mean(reciprocal_ranks),
        "hit_at_1": round(hits_at_1 / len(pairs), 4) if pairs else 0.0,
        "answer_faithfulness_at_1": mean(faithfulness_top),
        "answer_faithfulness_at_k": mean(faithfulness_all),
        "latency_ms": {
            "mean": round(statistics.fmean(latencies_ms), 3) if latencies_ms else 0.0,
            "p95": (
                round(
                    sorted(latencies_ms)[max(0, int(len(latencies_ms) * 0.95) - 1)],
                    3,
                )
                if latencies_ms
                else 0.0
            ),
            "max": round(max(latencies_ms), 3) if latencies_ms else 0.0,
        },
        "per_source": {
            src: {
                "pairs": int(b["count"]),
                "hit_at_1": round(b["hit@1"] / b["count"], 4),
                "mrr": round(b["reciprocal_rank_sum"] / b["count"], 4),
                "answer_faithfulness_at_k": round(b["faithfulness_sum"] / b["count"], 4),
            }
            for src, b in sorted(per_source.items())
        },
    }


def evaluate(max_k: int = 5) -> dict:
    rag_service.initialize()
    data = json.loads(DATASET_PATH.read_text(encoding="utf-8"))
    pairs = data["pairs"]
    if not pairs:
        raise SystemExit("QA dataset is empty. Run eval/build_qa_dataset.py first.")
    chunk_texts = [c.content for c in rag_service.chunks]

    scenarios = {
        scenario: _run_scenario(pairs, chunk_texts, scenario, max_k=max_k)
        for scenario in SCENARIOS
    }
    full = scenarios["full_question"]
    return {
        "retrieval_mode": rag_service.active_mode,
        "embedding_mode_setting": os.environ.get("EVAL_EMBEDDING_MODE", "tfidf"),
        "chunks_indexed": len(rag_service.chunks),
        "qa_pairs_evaluated": len(pairs),
        # Top-level fields keep the full-question scenario for backwards compatibility.
        "metrics": full["metrics"],
        "mrr": full["mrr"],
        "hit_at_1": full["hit_at_1"],
        "answer_faithfulness_at_1": full["answer_faithfulness_at_1"],
        "answer_faithfulness_at_k": full["answer_faithfulness_at_k"],
        "latency_ms": full["latency_ms"],
        "per_source": full["per_source"],
        "scenarios": scenarios,
    }


def _scenario_table(scenario_data: dict) -> list[str]:
    m = scenario_data["metrics"]
    return [
        "| Metric | Value |",
        "| :--- | ---: |",
        f"| Precision@1 | {m['precision@1']:.4f} |",
        f"| Precision@3 | {m['precision@3']:.4f} |",
        f"| Precision@5 | {m['precision@5']:.4f} |",
        f"| Recall@1 | {m['recall@1']:.4f} |",
        f"| Recall@3 | {m['recall@3']:.4f} |",
        f"| Recall@5 | {m['recall@5']:.4f} |",
        f"| MRR | {scenario_data['mrr']:.4f} |",
        f"| Hit@1 | {scenario_data['hit_at_1']:.4f} |",
        f"| Answer faithfulness (top-1 context) | {scenario_data['answer_faithfulness_at_1']:.4f} |",
        f"| Answer faithfulness (top-5 context) | {scenario_data['answer_faithfulness_at_k']:.4f} |",
        f"| Retrieval latency mean (ms) | {scenario_data['latency_ms']['mean']:.3f} |",
        f"| Retrieval latency p95 (ms) | {scenario_data['latency_ms']['p95']:.3f} |",
    ]


def write_report(summary: dict) -> tuple[Path, Path]:
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    json_path = REPORTS_DIR / "rag_eval_report.json"
    md_path = REPORTS_DIR / "rag_eval_report.md"
    payload = {"generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), **summary}
    json_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    scenarios = summary.get("scenarios") or {"full_question": summary}
    full = scenarios.get("full_question", summary)
    lines = [
        "# RAG Retrieval Evaluation Report",
        "",
        f"Generated: {payload['generated_at']}",
        "",
        "## Setup",
        "",
        f"- Retrieval mode: `{summary['retrieval_mode']}` (EMBEDDING_MODE setting: `{summary['embedding_mode_setting']}`)",
        f"- Chunks indexed: {summary['chunks_indexed']}",
        f"- QA pairs evaluated: {summary['qa_pairs_evaluated']} (extractive, verified against source docs)",
        "- Benchmark: `backend/eval/qa_dataset.json` (built by `backend/eval/build_qa_dataset.py`)",
        "- Scenario 1 `full_question`: the benchmark question with title and section hints.",
        "- Scenario 2 `key_term_only`: `what is said about '<key_term>'` (title and section hints removed).",
        "",
        "## Metrics — full_question (actual measured values)",
        "",
        *_scenario_table(full),
    ]
    if "key_term_only" in scenarios:
        lines += [
            "",
            "## Metrics — key_term_only (actual measured values)",
            "",
            *_scenario_table(scenarios["key_term_only"]),
        ]
    lines += [
        "",
        "## Per-source results (full_question)",
        "",
        "| Source | Pairs | Hit@1 | MRR | Faithfulness@5 |",
        "| :--- | ---: | ---: | ---: | ---: |",
    ]
    for src, b in full["per_source"].items():
        lines.append(
            f"| {src} | {b['pairs']} | {b['hit_at_1']:.4f} | {b['mrr']:.4f} | {b['answer_faithfulness_at_k']:.4f} |"
        )
    if "key_term_only" in scenarios:
        key_only = scenarios["key_term_only"]
        lines += [
            "",
            "## Per-source results (key_term_only)",
            "",
            "| Source | Pairs | Hit@1 | MRR | Faithfulness@5 |",
            "| :--- | ---: | ---: | ---: | ---: |",
        ]
        for src, b in key_only["per_source"].items():
            lines.append(
                f"| {src} | {b['pairs']} | {b['hit_at_1']:.4f} | {b['mrr']:.4f} | {b['answer_faithfulness_at_k']:.4f} |"
            )
    lines += [
        "",
        "## Method notes",
        "",
        "- A retrieved chunk counts as relevant when at least 80% of the gold answer tokens appear in it.",
        "- Precision@K divides relevant chunks in the top-K list by K; Recall@K divides by the number of relevant chunks accessible for that pair (usually 1).",
        "- Answer faithfulness is a lexical proxy: the share of gold answer content tokens present in the retrieved context. It shows whether the answer can be grounded in retrieved text. It is not an LLM-judge score.",
        "- The `full_question` scenario is easy because each question contains the document title and section name. The `key_term_only` scenario removes these hints and shows the drop in retrieval quality for ambiguous short queries.",
        "- These numbers apply only to the retriever with the shown mode. Dense FAISS retrieval is enabled only when `faiss` and `sentence-transformers` are installed and `EMBEDDING_MODE=local`; otherwise lexical BM25 + TF-IDF retrieval is used.",
    ]
    md_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return json_path, md_path


def main() -> None:
    summary = evaluate()
    json_path, md_path = write_report(summary)
    print(json.dumps({"json": str(json_path), "markdown": str(md_path), "summary": summary}, indent=2))


if __name__ == "__main__":
    main()
