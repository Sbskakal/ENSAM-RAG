Ingestion
=========

Ingestion has two phases: **registration** (save the PDF file + a document
row) and **indexing** (run the LangGraph ingestion graph to produce chunks and
embeddings).

Upload endpoints
----------------

=================================  ===========================================================
Endpoint                           Behaviour
=================================  ===========================================================
``POST /add``                      Upload one PDF (admin). Supports ``metadata_mode=auto|manual``,
                                   optional metadata fields and ``status``. Registers the document
                                   only; the client then calls ``POST /documents/{id}/reindex``.
``POST /add/bulk``                 Upload several PDFs, always ``auto``. Registers documents
                                   only; the client reindexes each accepted id.
``POST /documents``                Upload one or several PDFs with ``metadata_mode``. Registers
                                   documents **and** schedules ``process_document`` as a
                                   FastAPI background task. Multiple files force ``auto``.
=================================  ===========================================================

Registration
------------

1. **Read/validate the upload** (``services/documents.py``): extension/content
   type, empty check, size limit (``MAX_UPLOAD_MB``, default 50 MB).
2. **Validate PDF bytes** (``rag/validation.py``): the header ``%PDF-`` must
   appear in the first 1024 bytes; compute SHA-256.
3. **Deduplicate**: if a document with the same ``sha256`` exists, return 409
   with the existing document id. The ``UNIQUE(sha256)`` constraint is a
   second guard.
4. **Store the PDF** atomically as ``pdf/<sha256>.pdf``.
5. **Insert the document row** with ``status='waiting'``, ``metadata_mode``,
   ``file_path``, ``file_name``, ``file_size``, ``sha256``, ``uploaded_by``.

Metadata modes
--------------

``auto``
    Missing metadata fields may be filled from the PDF by the ingestion graph
    (LLM metadata proposal + Jev filière classifier).

``manual``
    Admin-provided name, filière, encadrant, author and year are authoritative;
    the LLM never rewrites them, including on reindex.

The ingestion graph
-------------------

``services/ingestion.py::process_document`` orchestrates the run; the graph in
``rag/graph.py`` only turns a PDF path into indexed chunks.

.. code-block:: text

   START
     -> hash_file
        -> duplicate? END
        -> otherwise load_text
             -> avg chars/page < 200 ? load_ocr -> propose_metadata
             -> otherwise                 propose_metadata
             -> split -> index -> END

Nodes
~~~~~

``hash_file``
    Recompute the file SHA-256 and check ``store.has_sha256`` (exists in
    ``chunks``). A duplicate ends the graph and the document status becomes
    ``error`` with ``status_detail.stage = "duplicate"``.

``load_text``
    ``PyMuPDFLoader`` produces one document per page (0-based page metadata).
    NUL bytes are replaced by spaces (PostgreSQL text cannot store them).

Scanned-PDF detection
    If average characters per page is below ``MIN_CHARS_PER_PAGE`` (200), the
    PDF is treated as scanned.

``load_ocr``
    Renders each page at 200 dpi with PyMuPDF and runs RapidOCR (CPU) on the
    image. Requires ``rapidocr-onnxruntime``; missing package raises an
    explicit error.

``propose_metadata``
    Skipped in ``manual`` mode. In ``auto`` mode, the first 3 pages (max 6000
    chars) are wrapped in ``<document>`` delimiters with an instruction to
    ignore embedded instructions (prompt-injection guard). The LLM is called
    in JSON mode and proposes: ``title``, ``author``, ``year``, ``filiere``,
    ``encadrant``, ``company``, ``keywords``. Failures return ``{}`` so
    ingestion continues.

    Filière classification (Jev): an explicit filière code/name on the cover
    page wins; a strong biomedical signal returns ``UNKNOWN``; otherwise one
    Jev request asks ``biomedical`` (noul) and ``filiere`` (choice among the
    filière descriptions). Confidence below 0.6 returns ``UNKNOWN``.

``split``
    ``RecursiveCharacterTextSplitter(chunk_size=1000, chunk_overlap=150)``;
    page numbers are converted to 1-based for citations.

``index``
    If no chunks were produced, stale vectors for the document are deleted and
    ``n_chunks = 0``. Otherwise chunk ids are ``"<document_id>:c:<i>"``;
    ``store.add_chunks`` embeds the texts and in one transaction deletes the
    document's previous chunks and inserts/replaces the new rows.

``propose_metadata`` and ``index`` use ``RetryPolicy(max_attempts=3)``.

Status lifecycle
----------------

.. code-block:: text

   (insert) -> waiting
   process_document start -> running
   n_chunks > 0 -> indexed
   duplicate / no extractable text / exception -> error
   reindex_document -> waiting -> running -> indexed | error

``process_document`` writes ``running`` at the start, updates metadata when
needed, then sets the final status and ``status_detail`` (pages, chunks,
sha256, metadata, mode, timestamps; on errors: stage and message). On any
exception, created vectors are deleted before setting ``error``. Only
``reindex_document`` sets ``waiting`` again.

Reindex, metadata edit and delete
---------------------------------

* ``POST /documents/{id}/reindex``: delete existing chunks, status -> waiting,
  rerun the full graph (auto mode re-proposes metadata; manual does not).
* ``PATCH /documents/{id}/metadata``: update allowed document fields only; no
  re-embedding needed because retrieval joins ``documents`` at query time.
* ``DELETE /documents/{id}``: delete chunks, delete the document row, delete
  the stored PDF from disk. Citations keep their text; their
  ``document_id`` becomes NULL.
