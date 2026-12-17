Database
========

Database ``rag_db`` on PostgreSQL 18 with pgvector. Schema files live in
``database/`` (``02_schema.sql``, migrations, ``03_seed.sql``, ``11_pgvector.sql``).

Tables
------

``users``
    ``id``, ``name``, ``role`` (``admin``/``user``), ``email``, ``password``
    (bcrypt hash), ``created_at``.

``documents``
    ``id``, ``name``, ``filiere`` (``filiere_enum``), ``encadrant``,
    ``author``, ``year``, ``company``, ``status`` (``document_status``),
    ``status_detail`` (JSONB), ``metadata_mode`` (``auto``/``manual``),
    ``keywords``, ``validated``, ``uploaded_by``, ``file_path``,
    ``file_name``, ``file_size``, ``sha256``, ``uploaded_at``.

``chunks``
    ``id`` (``"<document_id>:c:<n>"``), ``document_id`` (FK documents),
    ``page`` (1-based), ``content``, ``sha256``, ``embedding vector``,
    ``indexed_at``. HNSW cosine index.

``history``
    ``id``, ``titre``, ``creation_date``, ``user_id`` (FK users).

``messages``
    ``id``, ``id_history`` (FK history, cascade), ``date_creation``,
    ``message``, ``sender`` (``human``/``ai``), ``meta_data`` (FK citation,
    ``ON DELETE SET NULL``).

``citation``
    ``id``, ``document_id`` (FK documents, ``ON DELETE SET NULL``),
    ``document1`` (document name kept for display), ``filiere``,
    ``encadrant``, ``page``.

Enums
-----

``filiere_enum``
    ``IATD``, ``GED``, ``CIVIL``, ``GEE``, ``GIP``, ``GI-ILSI``, ``GME``,
    ``GMP``, ``GMS``, ``GM-CISM``, ``UNKNOWN``.

``document_status``
    ``waiting``, ``running``, ``indexed``, ``error``.

Relations
---------

* A user owns many histories; a history contains many messages (deleted in
  cascade).
* An AI message points to at most one citation via ``messages.meta_data``.
* A citation references at most one document; ``document1`` preserves the
  title if the document is later deleted.
* A document has many chunks. Chunk display metadata (title, author, filière,
  encadrant) is **not** copied into chunks; retrieval joins ``documents`` at
  query time, so metadata edits take effect immediately without reindexing.

Citation cleanup
----------------

Citations become orphaned when their referencing messages are removed. The
helper ``_drop_orphan_citations`` (``app/routers/histories.py``) deletes
citation rows that no message references anymore. It is called only by:

* ``DELETE /history/{id}``
* ``DELETE /messages/{id}``
* ``PATCH /messages/{id}`` (editing a human message deletes all later messages)

Reading messages (``GET /history/{id}/messages``) never deletes anything.
