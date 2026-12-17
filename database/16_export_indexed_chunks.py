"""Export the chunks of N indexed documents to a JSON file.

Each selected document includes its metadata and every chunk with the chunk
id, page, full text, and a metadata block in the same shape the retrieval
index returns (so it can be copied straight into prompts, tests or notebooks).

Usage (from the project root):
    python database/16_export_indexed_chunks.py
    python database/16_export_indexed_chunks.py --limit 100 \
        --output reports/chunks_100_indexed_docs.json
    python database/16_export_indexed_chunks.py --random --seed 42

Connection string: uses DATABASE_URL if set, otherwise the project default
(postgresql://postgres:123@127.0.0.1:5432/rag_db).
"""

from __future__ import annotations

import argparse
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

import psycopg
from psycopg.rows import dict_row

DEFAULT_DSN = "postgresql://postgres:123@127.0.0.1:5432/rag_db"
PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUTPUT = PROJECT_ROOT / "reports" / "chunks_100_indexed_docs.json"

DOCUMENTS_SQL = """
SELECT d.id AS document_id,
       d.name,
       d.filiere::text AS filiere,
       d.encadrant,
       d.author,
       d.year,
       d.company,
       d.keywords,
       d.status::text AS status,
       d.file_name,
       d.file_path,
       d.sha256
FROM documents d
WHERE d.status = 'indexed'
  AND EXISTS (SELECT 1 FROM chunks c WHERE c.document_id = d.id)
ORDER BY d.id
LIMIT %s
"""

RANDOM_DOCUMENTS_SQL = DOCUMENTS_SQL.replace("ORDER BY d.id", "ORDER BY random()")

CHUNKS_SQL = """
SELECT c.id,
       c.document_id,
       c.page,
       c.content,
       c.sha256
FROM chunks c
WHERE c.document_id = ANY(%s)
ORDER BY c.document_id,
         COALESCE(substring(c.id FROM ':c:(\\d+)$')::int, 0),
         c.id
"""


def _metadata(doc: dict, page: int, sha256: str) -> dict:
    """Chunk metadata mirroring the retrieval index shape."""
    return {
        "document_id": doc["document_id"],
        "title": doc.get("name") or "",
        "name": doc.get("name") or "",
        "author": doc.get("author") or "",
        "year": doc.get("year"),
        "filiere": doc.get("filiere") or "",
        "encadrant": doc.get("encadrant") or "",
        "company": doc.get("company") or "",
        "keywords": doc.get("keywords") or "",
        "page": page,
        "sha256": sha256 or doc.get("sha256") or "",
    }


def export_chunks(
    dsn: str,
    limit: int,
    output: Path,
    *,
    random_sample: bool = False,
    seed: int | None = None,
) -> dict:
    if random_sample and seed is not None:
        random.seed(seed)
        # Seed the SQL session so ORDER BY random() is reproducible.
        with psycopg.connect(dsn, row_factory=dict_row) as conn:
            conn.execute("SELECT setseed(%s)", ((seed % 1000) / 1000.0,))
            conn.commit()
            docs = conn.execute(
                RANDOM_DOCUMENTS_SQL, (limit,)
            ).fetchall()
    else:
        with psycopg.connect(dsn, row_factory=dict_row) as conn:
            docs = conn.execute(
                RANDOM_DOCUMENTS_SQL if random_sample else DOCUMENTS_SQL,
                (limit,),
            ).fetchall()

    doc_ids = [doc["document_id"] for doc in docs]
    chunks_by_doc: dict[int, list[dict]] = {doc_id: [] for doc_id in doc_ids}

    if doc_ids:
        with psycopg.connect(dsn, row_factory=dict_row) as conn:
            rows = conn.execute(CHUNKS_SQL, (doc_ids,)).fetchall()
            for row in rows:
                doc = next(
                    item for item in docs
                    if item["document_id"] == row["document_id"]
                )
                chunks_by_doc[row["document_id"]].append(
                    {
                        "id": row["id"],
                        "document_id": row["document_id"],
                        "page": row["page"],
                        "sha256": row["sha256"],
                        "text": row["content"],
                        "metadata": _metadata(doc, row["page"], row["sha256"]),
                    }
                )

    documents_out = []
    total_chunks = 0
    for doc in docs:
        chunks = chunks_by_doc.get(doc["document_id"], [])
        total_chunks += len(chunks)
        documents_out.append(
            {
                "document_id": doc["document_id"],
                "name": doc.get("name"),
                "filiere": doc.get("filiere"),
                "author": doc.get("author"),
                "encadrant": doc.get("encadrant"),
                "year": doc.get("year"),
                "company": doc.get("company"),
                "keywords": doc.get("keywords"),
                "status": doc.get("status"),
                "file_name": doc.get("file_name"),
                "file_path": doc.get("file_path"),
                "sha256": doc.get("sha256"),
                "chunk_count": len(chunks),
                "chunks": chunks,
            }
        )

    db_name = urlparse(dsn).path.lstrip("/") or None
    payload = {
        "exported_at": datetime.now(timezone.utc).isoformat(),
        "database": db_name,
        "document_limit": limit,
        "document_count": len(documents_out),
        "chunk_count": total_chunks,
        "documents": documents_out,
    }

    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", encoding="utf-8") as handle:
        json.dump(payload, handle, ensure_ascii=False, indent=2)

    return payload


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Export chunks of indexed documents to JSON."
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=100,
        help="Number of indexed documents to export (default: 100).",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT,
        help="Output JSON path (default: reports/chunks_100_indexed_docs.json).",
    )
    parser.add_argument(
        "--dsn",
        default=os.environ.get("DATABASE_URL", DEFAULT_DSN),
        help="PostgreSQL connection string (default: DATABASE_URL or project default).",
    )
    parser.add_argument(
        "--random",
        action="store_true",
        help="Pick a random sample instead of the first indexed documents by id.",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=None,
        help="Seed for deterministic random sampling (used with --random).",
    )
    args = parser.parse_args()

    payload = export_chunks(
        args.dsn,
        max(1, int(args.limit)),
        args.output,
        random_sample=args.random,
        seed=args.seed,
    )
    size_mb = args.output.stat().st_size / (1024 * 1024)
    print(
        f"Wrote {payload['document_count']} documents / "
        f"{payload['chunk_count']} chunks to {args.output} ({size_mb:.2f} MB)"
    )


if __name__ == "__main__":
    main()
