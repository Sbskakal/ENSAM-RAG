Architecture
============

Layers
------

.. code-block:: text

   +-----------------------+       +------------------------+       +----------------------+
   | React frontend        | HTTP  | FastAPI backend        | SQL   | PostgreSQL 18        |
   | Vite :5173            | ----> | uvicorn :8000          | ----> | + pgvector (rag_db)  |
   | /api/* proxy          | /api  | routers + services     |       |                      |
   +-----------------------+       +------------------------+       +----------------------+
                                           |      |
                                           |      +-----------------------------------+
                                           | HTTPS                                    |
                                           v                                          v
                              +-----------------------------+              +---------------------+
                              | OpenRouter APIs             |              | Disk: pdf/<sha>.pdf |
                              | chat LLM, embeddings, Jev   |              +---------------------+
                              +-----------------------------+

The backend is the only component that talks to PostgreSQL, the disk and the
external services.

Backend modules
---------------

========================================  ===============================================================
Module                                    Responsibility
========================================  ===============================================================
``backend/main.py``                       FastAPI app, CORS, router registration, ``GET /health``
``app/config.py``                         Environment settings and defaults
``app/db.py``                             Connection context manager and document helpers
``app/deps.py``                           ``get_db``, JWT creation/decoding, ``get_current_user``,
                                          ``require_admin``
``app/schemas.py``                        Pydantic request/response models
``app/routers/auth.py``                   ``POST /login``, ``GET /me``
``app/routers/users.py``                  Admin user CRUD
``app/routers/documents.py``              Admin document CRUD, ``POST /add``, ``/add/bulk``,
                                          file upload/download/replace/delete
``app/routers/ingestion.py``              ``POST /documents``, status, reindex, metadata, delete
``app/routers/chat.py``                   ``POST /chat``, ``POST /chat/stream`` (SSE)
``app/routers/histories.py``              History and message endpoints, orphan citation cleanup
``app/services/documents.py``             PDF validation, disk storage, registration, deletion
``app/services/ingestion.py``             Runs the ingestion graph, updates document statuses
``app/rag/graph.py``                      LangGraph ingestion graph (PDF -> chunks -> pgvector)
``app/rag/chat_graph.py``                 LangGraph chat decision graph
``app/rag/decision.py``                   Jev client: judge, grade, classify_filiere
``app/rag/rewrite.py``                    Rewrite prompt, payload validation
``app/rag/store.py``                      ``chunks`` queries (pgvector) and metadata SQL search
``app/rag/llm.py``                        LLM providers (OpenRouter / DeepSeek / fake)
``app/rag/embeddings.py``                 Embedding providers (sentence, openrouter, fake)
``app/rag/chat.py``                       Answer system prompt, generation, abstention messages
``app/rag/metadata.py``                   Metadata validation/merge helpers
``app/rag/validation.py``                 PDF magic-byte/size validation
========================================  ===============================================================

Request lifecycle
-----------------

1. The browser sends every request to ``/api/<path>``. The Vite dev server
   proxies it to FastAPI and strips the prefix.
2. FastAPI validates the body with Pydantic models.
3. Protected routes resolve the current user from the ``Authorization`` bearer
   token (``get_current_user``). Admin routes additionally check the role
   (``require_admin``).
4. Routers call services or RAG modules; database access uses short-lived
   psycopg connections (``with connection(...)`` commits on success).
5. Responses are returned as JSON, 204/202 statuses where appropriate, or as a
   Server-Sent Events stream for ``POST /chat/stream``.

Two workflows
-------------

Document ingestion
   Admin uploads a PDF (``POST /add`` or ``POST /add/bulk`` or
   ``POST /documents``). The file is validated, deduplicated by SHA-256, saved
   to disk and registered in ``documents``. Indexing runs the LangGraph
   ingestion graph: hashing, text extraction/OCR, metadata proposal,
   Jev filière classification, splitting and embedding into ``chunks``.
   Details: :doc:`ingestion`.

Conversation
   The user sends a question to ``POST /chat/stream``. The LangGraph decision
   graph runs guard -> Jev judge -> rewrite -> retrieval (vector or metadata)
   -> Jev grade -> generation, then saves the citation and AI message.
   Details: :doc:`chat`.
