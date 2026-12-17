"""Evaluate the live RAG decision pipeline with DeepEval.

Runs every question from the benchmark through the real backend chat graph
(query rewrite + Jev judge + pgvector retrieval + Jev grader + LLM answer),
then scores the result with:

* DeepEval LLM-as-a-judge metrics
    - Faithfulness (groundedness against the passages given to the generator)
    - Answer Relevancy
    - Contextual Precision / Contextual Recall / Contextual Relevancy
      (retrieval quality of the raw top-k passages)
    - Correctness (G-Eval against the gold answer)
* deterministic retrieval metrics against ``expected_source_ids``
    - hit@k, recall@k, MRR, top-1 hit, relevant-after-Jev hit, citation hit
* abstention accuracy on ``should_abstain`` cases
* cosine answer similarity with the configured backend embedding provider

The judge model and embedding provider come from ``backend/.env`` via the
project Settings (OpenRouter / DeepSeek / configured embeddings).

Usage (from the project root):
    python evaluation/run_deepeval.py
    python evaluation/run_deepeval.py --dataset evaluation/rag_test_set_50.json \
        --output evaluation/results/rag_test_set_50_results.json
"""

from __future__ import annotations

import argparse
import json
import math
import os
import sys
import time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path

os.environ.setdefault("DEEPEVAL_TELEMETRY_OPT_OUT", "YES")
os.environ.setdefault("CONFIDENT_TRACE_VERBOSE", "0")

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from backend.app.config import settings  # noqa: E402
from backend.app.rag.chat_graph import get_chat_graph  # noqa: E402
from backend.app.rag.embeddings import get_embeddings  # noqa: E402
from rag_report import generate_reports  # noqa: E402

from deepeval.metrics import (  # noqa: E402
    AnswerRelevancyMetric,
    ContextualPrecisionMetric,
    ContextualRecallMetric,
    ContextualRelevancyMetric,
    FaithfulnessMetric,
    GEval,
)
from deepeval.models import DeepEvalBaseEmbeddingModel  # noqa: E402
from deepeval.test_case import LLMTestCase, SingleTurnParams  # noqa: E402

DEFAULT_DATASET = PROJECT_ROOT / "evaluation" / "rag_benchmark.json"
DEFAULT_OUTPUT = PROJECT_ROOT / "evaluation" / "results" / "rag_deepeval_results.json"


# --------------------------------------------------------------------------- #
# Models
# --------------------------------------------------------------------------- #
class BackendEmbeddingModel(DeepEvalBaseEmbeddingModel):
    """DeepEval embedding adapter backed by the configured backend provider."""

    def __init__(self) -> None:
        self.provider = get_embeddings(settings)
        super().__init__(model=self.provider.name)

    def load_model(self, *args, **kwargs):
        return self.provider

    def embed_text(self, text: str) -> list[float]:
        return self.provider.encode([text])[0]

    async def a_embed_text(self, text: str) -> list[float]:
        return self.embed_text(text)

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        return self.provider.encode(texts)

    async def a_embed_texts(self, texts: list[str]) -> list[list[float]]:
        return self.embed_texts(texts)

    def get_model_name(self, *args, **kwargs) -> str:
        return self.provider.name


def build_judge_model():
    provider = settings.llm_provider
    if provider == "openrouter":
        from deepeval.models import OpenRouterModel

        return OpenRouterModel(
            model=settings.llm_model,
            api_key=settings.llm_api_key,
            base_url=settings.llm_base_url,
            temperature=0.0,
        )
    if provider == "deepseek":
        from deepeval.models import DeepSeekModel

        return DeepSeekModel(
            model=settings.llm_model,
            api_key=settings.llm_api_key,
            base_url=settings.llm_base_url,
            temperature=0.0,
        )
    raise RuntimeError(
        f"LLM_PROVIDER={provider!r} cannot act as a DeepEval judge; "
        "configure OpenRouter or DeepSeek in backend/.env."
    )


# --------------------------------------------------------------------------- #
# Helpers
# --------------------------------------------------------------------------- #
def _cosine(a: list[float], b: list[float]) -> float:
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    if na == 0 or nb == 0:
        return 0.0
    return dot / (na * nb)


def _metric_score(metric, test_case: LLMTestCase) -> dict:
    try:
        try:
            score = metric.measure(test_case, _show_indicator=False)
        except TypeError:
            score = metric.measure(test_case)
        return {
            "score": round(float(score), 4) if score is not None else None,
            "success": bool(getattr(metric, "success", False)),
            "reason": getattr(metric, "reason", None),
            "error": None,
        }
    except Exception as exc:  # pragma: no cover - judge/network dependent
        return {
            "score": None,
            "success": False,
            "reason": None,
            "error": f"{type(exc).__name__}: {exc}",
        }


def _retrieval_scores(expected: list[str], raw_ids: list[str], relevant_ids: list[str]):
    expected_set = set(expected)
    if not expected_set:
        return {
            "hit_at_k": None,
            "recall_at_k": None,
            "mrr": None,
            "top1_hit": None,
            "expected_rank": None,
            "graded_hit": None,
            "graded_recall": None,
            "citation_hit": None,
        }
    hits = [i for i, cid in enumerate(raw_ids) if cid in expected_set]
    found = set(raw_ids) & expected_set
    graded_found = set(relevant_ids) & expected_set
    return {
        "hit_at_k": bool(hits),
        "recall_at_k": round(len(found) / len(expected_set), 4),
        "mrr": round(1.0 / (hits[0] + 1), 4) if hits else 0.0,
        "top1_hit": bool(raw_ids and raw_ids[0] in expected_set),
        "expected_rank": hits[0] + 1 if hits else None,
        "graded_hit": bool(graded_found) if relevant_ids else False,
        "graded_recall": round(len(graded_found) / len(expected_set), 4)
        if relevant_ids
        else 0.0,
        "citation_hit": None,  # filled by caller with citation id
    }


def _run_pipeline(case: dict, *, top_k: int, embedder) -> dict:
    """Run the live RAG graph for one case and collect deterministic metrics."""
    started = time.perf_counter()
    result = {
        "id": case.get("id"),
        "category": case.get("category"),
        "input": case.get("input"),
        "expected_output": case.get("expected_output"),
        "expected_source_ids": case.get("expected_source_ids") or [],
        "expected_document_ids": case.get("expected_document_ids") or [],
        "should_abstain": bool(case.get("should_abstain", False)),
        "language": case.get("language"),
    }

    try:
        graph = get_chat_graph()
        state = graph.invoke(
            {
                "question": case["input"],
                "history": [],
                "top_k": top_k,
            }
        )
    except Exception as exc:  # pragma: no cover - runtime dependent
        result.update(
            {
                "error": f"{type(exc).__name__}: {exc}",
                "elapsed_seconds": round(time.perf_counter() - started, 2),
            }
        )
        return result

    raw_results = state.get("results") or []
    relevant_results = state.get("relevant") or []
    raw_ids = [str(item.get("id")) for item in raw_results]
    relevant_ids = [str(item.get("id")) for item in relevant_results]
    raw_contexts = [
        str(item.get("text") or "") for item in raw_results if item.get("text")
    ]
    relevant_contexts = [
        str(item.get("text") or "")
        for item in relevant_results
        if item.get("text")
    ]

    answer = (state.get("answer") or "").strip()
    route = state.get("route")
    sufficient = bool(state.get("sufficient"))
    predicted_abstain = (not sufficient) or (not relevant_results)
    citation_index = state.get("citation_index")
    cited_id = None
    if (
        isinstance(citation_index, int)
        and 0 <= citation_index < len(relevant_ids)
    ):
        cited_id = relevant_ids[citation_index]

    retrieval = _retrieval_scores(
        result["expected_source_ids"], raw_ids, relevant_ids
    )
    if retrieval["citation_hit"] is None and result["expected_source_ids"]:
        retrieval["citation_hit"] = (
            cited_id in set(result["expected_source_ids"])
            if cited_id
            else False
        )

    result.update(
        {
            "actual_output": answer,
            "route": route,
            "standalone_query": state.get("standalone_query"),
            "sufficient": sufficient,
            "predicted_abstain": predicted_abstain,
            "abstention_correct": predicted_abstain == result["should_abstain"],
            "retrieved_source_ids": raw_ids,
            "relevant_source_ids": relevant_ids,
            "cited_source_id": cited_id,
            "retrieval": retrieval,
            "retrieved_context_count": len(raw_contexts),
            "relevant_context_count": len(relevant_contexts),
            "raw_contexts": raw_contexts,
            "relevant_contexts": relevant_contexts,
            "metrics": {},
            "elapsed_seconds": round(time.perf_counter() - started, 2),
        }
    )

    # Configured embedding provider: semantic similarity to the gold answer.
    if not result["should_abstain"] and result["expected_output"]:
        try:
            vectors = embedder.embed_texts([answer, result["expected_output"]])
            result["embedding_answer_similarity"] = round(
                _cosine(vectors[0], vectors[1]), 4
            )
        except Exception as exc:  # pragma: no cover - network dependent
            result["embedding_answer_similarity"] = None
            result["embedding_error"] = f"{type(exc).__name__}: {exc}"
    return result


def _metric_tasks(result: dict) -> list[tuple[str, str, LLMTestCase]]:
    """Return DeepEval tasks (metric key, metric kind, test case) for a result."""
    if result.get("error") or result["should_abstain"]:
        return []
    tasks: list[tuple[str, str, LLMTestCase]] = []
    answer = result["actual_output"]
    tasks.append(
        (
            "correctness",
            "correctness",
            LLMTestCase(
                input=result["input"],
                actual_output=answer,
                expected_output=result["expected_output"],
            ),
        )
    )
    tasks.append(
        (
            "answer_relevancy",
            "answer_relevancy",
            LLMTestCase(
                input=result["input"],
                actual_output=answer,
                retrieval_context=result["relevant_contexts"]
                or result["raw_contexts"]
                or None,
            ),
        )
    )
    if result["relevant_contexts"] and answer:
        tasks.append(
            (
                "faithfulness",
                "faithfulness",
                LLMTestCase(
                    input=result["input"],
                    actual_output=answer,
                    retrieval_context=result["relevant_contexts"],
                ),
            )
        )
    if result["raw_contexts"]:
        context_case = LLMTestCase(
            input=result["input"],
            actual_output=answer,
            expected_output=result["expected_output"],
            retrieval_context=result["raw_contexts"],
        )
        for key in (
            "contextual_precision",
            "contextual_recall",
            "contextual_relevancy",
        ):
            tasks.append((key, key, context_case))
    return tasks


def _eval_metric(kind: str, test_case: LLMTestCase, judge, threshold: float) -> dict:
    if kind == "correctness":
        metric = GEval(
            name="Correctness",
            criteria=(
                "Determine whether the actual output is factually correct "
                "and covers the same facts as the expected output. Minor "
                "wording differences are acceptable."
            ),
            evaluation_params=[
                SingleTurnParams.INPUT,
                SingleTurnParams.ACTUAL_OUTPUT,
                SingleTurnParams.EXPECTED_OUTPUT,
            ],
            threshold=threshold,
            model=judge,
            async_mode=False,
        )
    elif kind == "answer_relevancy":
        metric = AnswerRelevancyMetric(
            threshold=threshold,
            model=judge,
            include_reason=True,
            async_mode=False,
        )
    elif kind == "faithfulness":
        metric = FaithfulnessMetric(
            threshold=threshold,
            model=judge,
            include_reason=True,
            async_mode=False,
        )
    elif kind == "contextual_precision":
        metric = ContextualPrecisionMetric(
            threshold=threshold,
            model=judge,
            include_reason=True,
            async_mode=False,
        )
    elif kind == "contextual_recall":
        metric = ContextualRecallMetric(
            threshold=threshold,
            model=judge,
            include_reason=True,
            async_mode=False,
        )
    elif kind == "contextual_relevancy":
        metric = ContextualRelevancyMetric(
            threshold=threshold,
            model=judge,
            include_reason=True,
            async_mode=False,
        )
    else:  # pragma: no cover - internal
        raise ValueError(f"unknown metric kind: {kind}")
    return _metric_score(metric, test_case)


def _finalize_case(result: dict) -> None:
    metrics = result.get("metrics") or {}
    result["overall_pass"] = bool(
        result.get("abstention_correct")
        if result.get("should_abstain")
        else (
            metrics.get("correctness", {}).get("success", False)
            and not result.get("predicted_abstain")
        )
    )
    # Avoid keeping huge context arrays in the final JSON.
    result.pop("raw_contexts", None)
    result.pop("relevant_contexts", None)


ALL_METRICS = [
    "faithfulness",
    "answer_relevancy",
    "contextual_precision",
    "contextual_recall",
    "contextual_relevancy",
    "correctness",
]


def _summarize(
    cases: list[dict],
    threshold: float,
    top_k: int,
    metric_keys: list[str] | None = None,
) -> dict:
    def mean(values):
        values = [v for v in values if isinstance(v, (int, float))]
        return round(sum(values) / len(values), 4) if values else None

    def rate(values):
        values = [v for v in values if isinstance(v, bool)]
        return round(sum(1 for v in values if v) / len(values), 4) if values else None

    by_category = defaultdict(list)
    for case in cases:
        by_category[case.get("category") or "unknown"].append(case)

    answerable = [c for c in cases if not c.get("should_abstain")]
    abstain_cases = [c for c in cases if c.get("should_abstain")]

    metric_keys = metric_keys or ALL_METRICS

    def block(items):
        return {
            "count": len(items),
            "overall_accuracy": rate([c.get("overall_pass") for c in items]),
            "abstention_accuracy": rate(
                [c.get("abstention_correct") for c in items]
            ),
            "retrieval_hit_at_k": rate(
                [
                    (c.get("retrieval") or {}).get("hit_at_k")
                    for c in items
                    if not c.get("should_abstain")
                ]
            ),
            "retrieval_recall_at_k": mean(
                [
                    (c.get("retrieval") or {}).get("recall_at_k")
                    for c in items
                    if not c.get("should_abstain")
                ]
            ),
            "retrieval_mrr": mean(
                [
                    (c.get("retrieval") or {}).get("mrr")
                    for c in items
                    if not c.get("should_abstain")
                ]
            ),
            "retrieval_top1_hit": rate(
                [
                    (c.get("retrieval") or {}).get("top1_hit")
                    for c in items
                    if not c.get("should_abstain")
                ]
            ),
            "graded_relevant_hit": rate(
                [
                    (c.get("retrieval") or {}).get("graded_hit")
                    for c in items
                    if not c.get("should_abstain")
                ]
            ),
            "citation_hit": rate(
                [
                    (c.get("retrieval") or {}).get("citation_hit")
                    for c in items
                    if not c.get("should_abstain")
                ]
            ),
            "embedding_answer_similarity": mean(
                [c.get("embedding_answer_similarity") for c in items]
            ),
            "deep_eval": {
                key: {
                    "mean_score": mean(
                        [
                            (c.get("metrics") or {}).get(key, {}).get("score")
                            for c in items
                        ]
                    ),
                    "pass_rate": rate(
                        [
                            (c.get("metrics") or {}).get(key, {}).get("success")
                            for c in items
                            if (
                                c.get("metrics") or {}
                            ).get(key, {}).get("score") is not None
                        ]
                    ),
                }
                for key in metric_keys
            },
        }

    return {
        "dataset_name": None,
        "threshold": threshold,
        "top_k": top_k,
        "total_cases": len(cases),
        "answerable_cases": len(answerable),
        "abstention_cases": len(abstain_cases),
        "overall": block(cases),
        "answerable": block(answerable),
        "abstention": block(abstain_cases),
        "by_category": {
            category: block(items)
            for category, items in sorted(by_category.items())
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Run the live RAG pipeline and evaluate it with DeepEval."
    )
    parser.add_argument(
        "--dataset",
        type=Path,
        default=DEFAULT_DATASET,
        help="Benchmark JSON file (default: evaluation/rag_benchmark.json).",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT,
        help="Results JSON file (default: evaluation/results/rag_deepeval_results.json).",
    )
    parser.add_argument("--top-k", type=int, default=10)
    parser.add_argument("--threshold", type=float, default=0.7)
    parser.add_argument(
        "--workers",
        type=int,
        default=4,
        help="Concurrent pipeline runs (default: 4).",
    )
    parser.add_argument(
        "--metric-workers",
        type=int,
        default=6,
        help="Concurrent DeepEval metric calls (default: 6).",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Only evaluate the first N cases (debugging).",
    )
    parser.add_argument(
        "--sample",
        type=int,
        default=None,
        help="Stratified balanced sample of N cases across categories.",
    )
    parser.add_argument(
        "--metrics",
        type=str,
        default=",".join(ALL_METRICS),
        help=f"Comma-separated DeepEval metrics (default all: {','.join(ALL_METRICS)}).",
    )
    parser.add_argument(
        "--report-html",
        type=Path,
        default=None,
        help="HTML visual report path (default: <output>_report.html).",
    )
    parser.add_argument(
        "--report-pdf",
        type=Path,
        default=None,
        help="PDF report path (default: <output>_report.pdf).",
    )
    parser.add_argument(
        "--no-report",
        action="store_true",
        help="Do not generate the HTML/PDF visual report.",
    )
    args = parser.parse_args()

    data = json.loads(args.dataset.read_text(encoding="utf-8"))
    cases = data if isinstance(data, list) else data.get("test_cases") or []
    if args.limit:
        cases = cases[: args.limit]
    if args.sample and args.sample < len(cases):
        by_category: dict[str, list[dict]] = defaultdict(list)
        for case in cases:
            by_category[case.get("category") or "unknown"].append(case)
        selected: list[dict] = []
        keys = sorted(by_category)
        row = 0
        while len(selected) < args.sample:
            added = False
            for key in keys:
                if row < len(by_category[key]) and len(selected) < args.sample:
                    selected.append(by_category[key][row])
                    added = True
            if not added:
                break
            row += 1
        cases = selected

    enabled_metrics = {
        item.strip() for item in args.metrics.split(",") if item.strip()
    }

    judge = build_judge_model()
    embedder = BackendEmbeddingModel()

    print(
        f"Evaluating {len(cases)} cases from {args.dataset} "
        f"(top_k={args.top_k}, threshold={args.threshold}, "
        f"workers={args.workers}, metric_workers={args.metric_workers})"
    )
    print(
        f"Judge: {settings.llm_provider}/{settings.llm_model} | "
        f"Embeddings: {embedder.get_model_name()}"
    )

    started = time.perf_counter()

    # Stage 1: run the live RAG pipeline for each case.
    results = []
    print("\n--- Stage 1: live RAG pipeline ---")
    with ThreadPoolExecutor(max_workers=max(1, args.workers)) as pool:
        futures = {
            pool.submit(
                _run_pipeline,
                case,
                top_k=args.top_k,
                embedder=embedder,
            ): case
            for case in cases
        }
        done = 0
        for future in as_completed(futures):
            case = futures[future]
            try:
                item = future.result()
            except Exception as exc:  # pragma: no cover - defensive
                item = {
                    "id": case.get("id"),
                    "category": case.get("category"),
                    "input": case.get("input"),
                    "expected_output": case.get("expected_output"),
                    "expected_source_ids": case.get("expected_source_ids") or [],
                    "should_abstain": bool(case.get("should_abstain", False)),
                    "error": f"{type(exc).__name__}: {exc}",
                }
            results.append(item)
            done += 1
            if item.get("error"):
                status = "ERROR"
            else:
                status = (
                    "abstain"
                    if item.get("predicted_abstain")
                    else f"route={item.get('route')}"
                )
            print(
                f"[{done}/{len(cases)}] {item.get('id')} "
                f"({item.get('category')}) {status} "
                f"{item.get('elapsed_seconds', '?')}s"
            )

    results.sort(key=lambda item: str(item.get("id") or ""))

    # Stage 2: DeepEval metrics, one concurrent task per (case, metric).
    task_specs = []
    for index, result in enumerate(results):
        result["metrics"] = {}
        if result.get("error") or result.get("should_abstain"):
            continue
        if (
            "faithfulness" in enabled_metrics
            and not (result.get("relevant_contexts") and result.get("actual_output"))
        ):
            result["metrics"]["faithfulness"] = {
                "score": None,
                "success": False,
                "reason": None,
                "error": "no relevant context passed to generation",
            }
        if not result.get("raw_contexts"):
            for key in (
                "contextual_precision",
                "contextual_recall",
                "contextual_relevancy",
            ):
                if key in enabled_metrics:
                    result["metrics"][key] = {
                        "score": 0.0,
                        "success": False,
                        "reason": "no passages retrieved",
                        "error": None,
                    }
        for key, kind, test_case in _metric_tasks(result):
            if key in enabled_metrics:
                task_specs.append((index, key, kind, test_case))

    print(f"\n--- Stage 2: {len(task_specs)} DeepEval metric calls ---")
    with ThreadPoolExecutor(max_workers=max(1, args.metric_workers)) as pool:
        futures = {
            pool.submit(
                _eval_metric, kind, test_case, judge, args.threshold
            ): (index, key)
            for index, key, kind, test_case in task_specs
        }
        metric_done = 0
        for future in as_completed(futures):
            index, key = futures[future]
            try:
                value = future.result()
            except Exception as exc:  # pragma: no cover - defensive
                value = {
                    "score": None,
                    "success": False,
                    "reason": None,
                    "error": f"{type(exc).__name__}: {exc}",
                }
            results[index]["metrics"][key] = value
            metric_done += 1
            if metric_done % 10 == 0 or metric_done == len(task_specs):
                print(
                    f"metrics [{metric_done}/{len(task_specs)}] "
                    f"{results[index].get('id')}:{key} "
                    f"score={value.get('score')}"
                )

    for result in results:
        _finalize_case(result)
    results.sort(key=lambda item: str(item.get("id") or ""))
    metric_keys_for_summary = [k for k in ALL_METRICS if k in enabled_metrics]
    summary = _summarize(
        results, args.threshold, args.top_k, metric_keys_for_summary
    )
    payload = {
        "evaluated_at": datetime.now(timezone.utc).isoformat(),
        "dataset": str(args.dataset),
        "dataset_name": data.get("dataset_name")
        if isinstance(data, dict)
        else args.dataset.stem,
        "pipeline_mode": "live decision graph (auto): judge/rewrite/pgvector/grade/generate",
        "judge_model": f"{settings.llm_provider}/{settings.llm_model}",
        "embedding_provider": settings.embedding_provider,
        "embedding_model": settings.embedding_model,
        "top_k": args.top_k,
        "threshold": args.threshold,
        "elapsed_seconds": round(time.perf_counter() - started, 2),
        "summary": summary,
        "cases": results,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    overall = summary["overall"]
    print("\n=== OVERALL ===")
    print(f"cases: {overall['count']}")
    print(f"overall_accuracy: {overall['overall_accuracy']}")
    print(f"abstention_accuracy: {overall['abstention_accuracy']}")
    print(f"retrieval hit@k: {overall['retrieval_hit_at_k']}")
    print(f"retrieval recall@k: {overall['retrieval_recall_at_k']}")
    print(f"retrieval MRR: {overall['retrieval_mrr']}")
    print(f"retrieval top1 hit: {overall['retrieval_top1_hit']}")
    print(f"graded relevant hit: {overall['graded_relevant_hit']}")
    print(f"citation hit: {overall['citation_hit']}")
    print(f"embedding answer similarity: {overall['embedding_answer_similarity']}")
    for key, values in overall["deep_eval"].items():
        print(
            f"{key}: mean={values['mean_score']} pass_rate={values['pass_rate']}"
        )
    print(f"\nResults written to {args.output} ({payload['elapsed_seconds']}s)")

    if not args.no_report:
        written = generate_reports(
            payload,
            args.output,
            html_output=args.report_html,
            pdf_output=args.report_pdf,
        )
        for kind, path in written.items():
            print(f"{kind.upper()} report written to {path}")


if __name__ == "__main__":
    main()
