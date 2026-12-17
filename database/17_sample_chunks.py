"""Keep 10 consecutive chunks per document from the exported chunks JSON.

Reads the JSON produced by ``16_export_indexed_chunks.py``, picks a random
starting chunk for each document and keeps ``--count`` consecutive chunks
(default 10, taking all chunks when a document has fewer than 10). Each kept
chunk keeps only ``id``, ``document_id``, ``page`` and ``text``.

Usage (from the project root):
    python database/17_sample_chunks.py
    python database/17_sample_chunks.py --count 10 --seed 42 \
        --input reports/chunks_100_indexed_docs.json \
        --output reports/chunks_100_docs_10_each.json
"""

from __future__ import annotations

import argparse
import json
import random
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_INPUT = PROJECT_ROOT / "reports" / "chunks_100_indexed_docs.json"
DEFAULT_OUTPUT = PROJECT_ROOT / "reports" / "chunks_100_docs_10_each.json"

KEEP_FIELDS = ("id", "document_id", "page", "text")


def sample_documents(source: dict, count: int, rng: random.Random) -> dict:
    sampled_documents = []
    total_chunks = 0

    for doc in source.get("documents", []):
        chunks = doc.get("chunks") or []
        if not chunks:
            continue

        if len(chunks) <= count:
            start = 0
            chosen = chunks
        else:
            # Start anywhere that still leaves `count` consecutive chunks.
            start = rng.randint(0, len(chunks) - count)
            chosen = chunks[start : start + count]

        reduced = [
            {field: chunk.get(field) for field in KEEP_FIELDS}
            for chunk in chosen
        ]
        total_chunks += len(reduced)
        sampled_documents.append(
            {
                "document_id": doc.get("document_id"),
                "start_index": start,
                "chunk_count": len(reduced),
                "chunks": reduced,
            }
        )

    return {
        "source_file": source.get("database"),
        "requested_per_document": count,
        "document_count": len(sampled_documents),
        "chunk_count": total_chunks,
        "documents": sampled_documents,
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Keep N consecutive chunks per document from an export JSON."
    )
    parser.add_argument(
        "--input",
        type=Path,
        default=DEFAULT_INPUT,
        help="Input JSON file (default: reports/chunks_100_indexed_docs.json).",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT,
        help="Output JSON file (default: reports/chunks_100_docs_10_each.json).",
    )
    parser.add_argument(
        "--count",
        type=int,
        default=10,
        help="Consecutive chunks kept per document (default: 10).",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=None,
        help="Optional seed for reproducible random starting indices.",
    )
    args = parser.parse_args()

    count = max(1, int(args.count))
    with args.input.open("r", encoding="utf-8") as handle:
        source = json.load(handle)

    rng = random.Random(args.seed)
    result = sample_documents(source, count, rng)

    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", encoding="utf-8") as handle:
        json.dump(result, handle, ensure_ascii=False, indent=2)

    print(
        f"Wrote {result['document_count']} documents / "
        f"{result['chunk_count']} chunks to {args.output}"
    )


if __name__ == "__main__":
    main()
