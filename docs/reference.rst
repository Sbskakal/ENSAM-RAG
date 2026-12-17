Reference
=========

Environment variables
---------------------

.. list-table::
   :header-rows: 1

   * - Variable
     - Default / meaning
   * - ``DATABASE_URL``
     - ``postgresql://postgres:123@127.0.0.1:5432/rag_db``
   * - ``JWT_SECRET_KEY``
     - JWT HS256 signing key (change in production)
   * - ``ACCESS_TOKEN_EXPIRE_MINUTES``
     - 1440 (24 hours)
   * - ``CORS_ORIGINS``
     - ``http://localhost:5173,http://127.0.0.1:5173``
   * - ``PDF_DIR``
     - ``<project>/pdf``
   * - ``DATA_DIR``
     - ``backend/data``
   * - ``MAX_UPLOAD_MB``
     - 50
   * - ``EMBEDDING_PROVIDER``
     - ``sentence``, ``openrouter``/``qwen``, ``fake``
   * - ``EMBEDDING_MODEL``
     - sentence-transformers model or ``qwen/qwen3-embedding-8b``
   * - ``EMBEDDING_DIMENSIONS``
     - 384 (sentence) / 1024 (openrouter)
   * - ``EMBEDDING_BASE_URL``
     - OpenRouter base URL for openrouter provider
   * - ``EMBEDDING_API_KEY``
     - defaults to the OpenRouter key
   * - ``LLM_PROVIDER``
     - ``auto`` (openrouter if key present, else deepseek, else fake)
   * - ``LLM_MODEL``
     - ``qwen/qwen4-35b-a3b`` (OpenRouter) or ``deepseek-chat``
   * - ``LLM_BASE_URL``
     - provider base URL
   * - ``OPENROUTER_API_KEY``
     - OpenRouter key
   * - ``DEEPSEEK_API_KEY``
     - DeepSeek key
   * - ``DECISION_ENABLED``
     - ``auto`` (enabled when an OpenRouter key is present)
   * - ``DECISION_MODEL``
     - ``typesafe/jev-1.14``
   * - ``DECISION_API_KEY``
     - defaults to OpenRouter key
   * - ``DECISION_BASE_URL``
     - ``https://openrouter.ai/api/alpha/decisions``
   * - ``DECISION_TIMEOUT``
     - 3.0 seconds per attempt
   * - ``DECISION_THRESHOLD``
     - 0.5 (passage relevance threshold)
   * - ``REWRITE_ENABLED``
     - ``auto`` (enabled when a chat provider key exists)
   * - ``REWRITE_MODEL``
     - defaults to ``LLM_MODEL``

Key code paths
--------------

Chat
    ``routers/chat.py`` -> ``rag/chat_graph.py`` -> ``rag/decision.py`` /
    ``rag/rewrite.py`` / ``rag/store.py`` / ``rag/chat.py``.

Ingestion
    ``routers/documents.py`` / ``routers/ingestion.py`` ->
    ``services/documents.py`` / ``services/ingestion.py`` -> ``rag/graph.py``
    -> ``rag/store.py`` / ``rag/llm.py`` / ``rag/decision.py``.

Conversations
    ``routers/histories.py`` with ``_drop_orphan_citations``.

Security
    ``deps.py`` for JWT and role checks; ``routers/auth.py`` for login.

Glossary
--------

Chunk
    A piece of a PDF page (<= 1000 characters, overlap 150), stored with a
    1-based page number and an embedding vector in ``chunks``.

Citation
    A row in ``citation`` created from the chosen retrieval result; referenced
    by ``messages.meta_data`` and rendered as the citation card in the UI.

Jev
    Typed-decision model (``typesafe/jev-1.14``) answering ``noul``
    (probability) and ``choice`` questions. Used for judge, grading and
    filière classification.

Metadata route
    Exact SQL search on ``documents`` triggered when the rewrite extracted an
    explicit ``filiere``, ``encadrant`` or ``author`` filter.

RAG route
    Semantic vector search on ``chunks`` using pgvector cosine distance.
