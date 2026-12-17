"""Build a balanced RAG evaluation benchmark grounded in the real corpus.

It combines validated cases from ``evaluation/rag_test_set_50.json`` (whose
contexts match real chunks exported from ``rag_db``) with newly generated
multi-chunk and unanswerable cases. Output: ``evaluation/rag_benchmark.json``.

Usage (from the project root):
    python evaluation/build_benchmark.py
"""

from __future__ import annotations

import json
import random
import re
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from backend.app.config import settings  # noqa: E402
from backend.app.rag.llm import get_chat_llm  # noqa: E402

EXPORT_PATH = PROJECT_ROOT / "reports" / "chunks_100_indexed_docs.json"
EXISTING_PATH = PROJECT_ROOT / "evaluation" / "rag_test_set_50.json"
OUTPUT_PATH = PROJECT_ROOT / "evaluation" / "rag_benchmark.json"

RNG_SEED = 42


def _extract_json(text: str) -> dict:
    start = text.find("{")
    end = text.rfind("}")
    if start == -1 or end <= start:
        raise ValueError("no JSON object in reply")
    return json.loads(text[start : end + 1])


def _chat_json(llm, system: str, user: str, retries: int = 2) -> dict:
    last = None
    for _ in range(retries + 1):
        try:
            reply = llm.chat(
                [
                    {"role": "system", "content": system},
                    {"role": "user", "content": user},
                ]
            )
            data = _extract_json(reply)
            if isinstance(data, dict):
                return data
        except Exception as exc:  # pragma: no cover - network dependent
            last = exc
    raise RuntimeError(f"LLM JSON generation failed: {last}")


def _clean_chunks(chunks: list[dict]) -> list[dict]:
    """Rank chunks by how clean/readable their extracted text is."""
    scored = []
    for chunk in chunks:
        text = (chunk.get("text") or "").strip()
        if len(text) < 320:
            continue
        alpha = sum(ch.isalpha() for ch in text) / len(text)
        if alpha < 0.55:
            continue
        words = text.split()
        long_ratio = sum(1 for w in words if len(w) >= 3) / max(1, len(words))
        digit_ratio = sum(ch.isdigit() for ch in text) / len(text)
        score = alpha * 0.5 + long_ratio * 0.4 - digit_ratio * 0.3
        scored.append((score, chunk))
    scored.sort(key=lambda item: item[0], reverse=True)
    return [chunk for _, chunk in scored]


def _condense_existing(case: dict, new_id: str, index: int) -> dict:
    return {
        "id": new_id,
        "index": index,
        "source_case_id": case["id"],
        "input": case["input"],
        "expected_output": case["expected_output"],
        "context": case["context"],
        "expected_source_ids": case["expected_source_ids"],
        "expected_document_ids": [
            int(doc_id) for doc_id in (case.get("expected_document_ids") or [])
        ],
        "category": case["category"],
        "should_abstain": bool(case.get("should_abstain", False)),
    }


def main() -> None:
    export = json.loads(EXPORT_PATH.read_text(encoding="utf-8"))
    existing = json.loads(EXISTING_PATH.read_text(encoding="utf-8"))
    rng = random.Random(RNG_SEED)
    llm = get_chat_llm(settings)

    chunk_by_id = {}
    doc_by_chunk = {}
    for doc in export["documents"]:
        for chunk in doc["chunks"]:
            chunk_by_id[chunk["id"]] = chunk
            doc_by_chunk[chunk["id"]] = doc

    # Use cases from the validated set whose source exists in the export.
    valid_existing = [
        case
        for case in existing
        if all(cid in chunk_by_id for cid in case.get("expected_source_ids", []))
        and len(case.get("context", [])) == 1
    ]

    # Categories already present in the validated set.
    numerical_ids = {"rag-003", "rag-022", "rag-033", "rag-048"}
    single_pool = [
        case
        for case in valid_existing
        if case.get("category") == "single_document_lookup"
        and case["id"] not in numerical_ids
        and case["id"] != "rag-010"  # answer relies on the previous chunk's number
    ]
    numerical_pool = [
        case
        for case in valid_existing
        if case["id"] in numerical_ids
    ]

    used_ids: set[str] = set()
    cases: list[dict] = []

    def add_existing(case: dict, category: str, expected_doc_ids=None) -> None:
        if case["id"] in used_ids:
            return
        used_ids.add(case["id"])
        item = _condense_existing(
            case, f"bench-{len(cases) + 1:03d}", len(cases) + 1
        )
        item["category"] = category
        item["expected_document_ids"] = expected_doc_ids or [
            doc_by_chunk[cid]["document_id"]
            for cid in case["expected_source_ids"]
            if cid in doc_by_chunk
        ]
        cases.append(item)

    # 12 single-document lookups (varied documents).
    for case in rng.sample(single_pool, 12):
        add_existing(case, "single_document_lookup")

    # 4 numerical / quantitative extraction cases.
    for case in numerical_pool[:4]:
        add_existing(case, "numerical_reasoning")

    # 5 paraphrased lookups: same source + gold answer, reworded question.
    paraphrase_pool = [
        case
        for case in valid_existing
        if case["id"] not in used_ids and case.get("category") == "single_document_lookup"
    ]
    for case in rng.sample(paraphrase_pool, 5):
        used_ids.add(case["id"])
        user = (
            "Rewrite the following question so it has the same meaning and asks "
            "for the same facts, but uses different wording / synonyms. Do not "
            "change the scope and do not answer it.\n\n"
            f"Question: {case['input']}\n\n"
            'Return ONLY JSON: {"question": "..."}'
        )
        try:
            data = _chat_json(
                llm,
                "You rewrite evaluation questions. Return only valid JSON.",
                user,
            )
            question = str(data.get("question") or "").strip()
        except Exception:
            question = ""
        if not question:
            question = f"Could you explain: {case['input']}"
        item = _condense_existing(
            case, f"bench-{len(cases) + 1:03d}", len(cases) + 1
        )
        item["input"] = question
        item["category"] = "paraphrased_lookup"
        item["expected_document_ids"] = [
            doc_by_chunk[cid]["document_id"]
            for cid in case["expected_source_ids"]
            if cid in doc_by_chunk
        ]
        cases.append(item)

    # 5 multi-chunk synthesis cases generated from pairs of real chunks.
    # 3 adjacent pairs inside one document, 2 cross-document pairs.
    doc_pool = [
        doc
        for doc in export["documents"]
        if len([c for c in doc["chunks"] if c["id"] in chunk_by_id]) >= 10
    ]
    candidate_docs = rng.sample(doc_pool, min(10, len(doc_pool)))
    pair_candidates: list[tuple[dict, dict]] = []
    for doc in candidate_docs:
        clean = _clean_chunks(doc["chunks"])
        if len(clean) < 2:
            continue
        # Adjacent original chunks (same document, consecutive ids).
        ordered = sorted(
            doc["chunks"],
            key=lambda c: int(
                re.search(r":c:(\d+)$", c["id"]).group(1)
            ),
        )
        for first, second in zip(ordered, ordered[1:]):
            if first["id"] in chunk_by_id and second["id"] in chunk_by_id:
                t1 = (first.get("text") or "").strip()
                t2 = (second.get("text") or "").strip()
                if len(t1) >= 300 and len(t2) >= 300:
                    pair_candidates.append((first, second))
    rng.shuffle(pair_candidates)
    chosen_pairs = pair_candidates[:3]

    cross_candidates = []
    for doc in candidate_docs[3:]:
        clean = _clean_chunks(doc["chunks"])
        if clean:
            cross_candidates.append(clean[0])
    rng.shuffle(cross_candidates)
    for first, second in zip(cross_candidates[0::2], cross_candidates[1::2]):
        if len(chosen_pairs) >= 5:
            break
        chosen_pairs.append((first, second))

    for first, second in chosen_pairs[:5]:
        user = (
            "Create ONE question that requires information from BOTH passages "
            "below to answer correctly, plus a concise gold answer that uses "
            "only facts from the two passages. Answer in the language of the "
            "passages. Do not invent facts.\n\n"
            f"<passage1>\n{first['text']}\n</passage1>\n\n"
            f"<passage2>\n{second['text']}\n</passage2>\n\n"
            'Return ONLY JSON: {"question": "...", "answer": "..."}'
        )
        try:
            data = _chat_json(
                llm,
                "You create grounded RAG evaluation questions. Return only valid JSON.",
                user,
            )
            question = str(data.get("question") or "").strip()
            answer = str(data.get("answer") or "").strip()
        except Exception as exc:
            print("Warning: multi generation failed:", exc)
            continue
        if not question or not answer:
            continue
        item = {
            "id": f"bench-{len(cases) + 1:03d}",
            "index": len(cases) + 1,
            "input": question,
            "expected_output": answer,
            "context": [first["text"], second["text"]],
            "expected_source_ids": [first["id"], second["id"]],
            "expected_document_ids": [
                doc_by_chunk[first["id"]]["document_id"],
                doc_by_chunk[second["id"]]["document_id"],
            ],
            "category": "multi_chunk_synthesis",
            "should_abstain": False,
        }
        cases.append(item)

    # 4 unanswerable / abstention cases: topics absent from the thesis corpus.
    abstain_questions = [
        (
            "What is the current monthly price of a Netflix Premium "
            "subscription in Morocco?",
            "en",
        ),
        (
            "Who won the 2022 FIFA World Cup final and what was the score?",
            "en",
        ),
        (
            "Quelle est la recette traditionnelle du couscous royal aux sept "
            "légumes ?",
            "fr",
        ),
        (
            "Quels sont les horaires d'ouverture de la bibliothèque municipale "
            "de Casablanca le week-end ?",
            "fr",
        ),
    ]
    for question, lang in abstain_questions:
        item = {
            "id": f"bench-{len(cases) + 1:03d}",
            "index": len(cases) + 1,
            "input": question,
            "expected_output": (
                "I cannot answer this question from the provided documents."
                if lang == "en"
                else "Je ne peux pas répondre à cette question à partir des "
                "documents fournis."
            ),
            "context": [],
            "expected_source_ids": [],
            "expected_document_ids": [],
            "category": "unanswerable_abstention",
            "should_abstain": True,
            "language": lang,
        }
        cases.append(item)

    # Fill language tags where trivial.
    for item in cases:
        if "language" not in item:
            text = f"{item['input']} {item['expected_output']}"
            item["language"] = (
                "fr"
                if any(
                    w in text.lower()
                    for w in ("quel", "quelle", "quels", "quelles", "est ", "sont ")
                )
                else "en"
            )
        item["expected_document_ids"] = sorted(
            set(item.get("expected_document_ids") or [])
        )

    payload = {
        "dataset_name": "ensam_rag_benchmark_30",
        "version": "1.0",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "source_export": str(EXPORT_PATH.relative_to(PROJECT_ROOT)).replace("\\", "/"),
        "source_existing": str(EXISTING_PATH.relative_to(PROJECT_ROOT)).replace("\\", "/"),
        "total_samples": len(cases),
        "category_counts": dict(Counter(c["category"] for c in cases)),
        "test_cases": cases,
    }
    OUTPUT_PATH.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(
        f"Wrote {len(cases)} cases to {OUTPUT_PATH}: "
        f"{dict(Counter(c['category'] for c in cases))}"
    )


if __name__ == "__main__":
    main()
