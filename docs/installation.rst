Installation
============

Prerequisites
-------------

* Python 3.11+ (3.12/3.13 used in development).
* Node.js 18+ and npm.
* Docker with the ``pgvector/pgvector:pg18`` image.
* An OpenRouter API key (for the chat LLM, embeddings and Jev), or a
  DeepSeek key for the chat LLM. A ``fake`` provider exists for offline tests.

Database setup
--------------

The local PostgreSQL data lives in ``./bd``; uploaded PDFs live in ``./pdf``.

.. code-block:: bash

   docker run -d --name my-postgres \
     -e POSTGRES_PASSWORD=123 -p 5432:5432 \
     -v "$PWD/bd:/var/lib/postgresql" \
     pgvector/pgvector:pg18

   # If the container is stopped:
   docker start my-postgres

   # Fresh database:
   docker exec -i my-postgres psql -U postgres -v ON_ERROR_STOP=1 < database/01_create_database.sql
   docker exec -i my-postgres psql -U postgres -d rag_db -v ON_ERROR_STOP=1 < database/02_schema.sql
   docker exec -i my-postgres psql -U postgres -d rag_db -v ON_ERROR_STOP=1 < database/03_seed.sql
   docker exec -i my-postgres psql -U postgres -d rag_db -v ON_ERROR_STOP=1 < database/11_pgvector.sql

Demo accounts
-------------

.. list-table::
   :header-rows: 1

   * - Email
     - Password
     - Role
   * - ``admin@ensam.edu.ma``
     - ``admin123``
     - admin
   * - ``user@ensam.edu.ma``
     - ``user123``
     - user
   * - ``lina@ensam.edu.ma``
     - ``lina123``
     - user

Passwords are stored as bcrypt hashes produced by PostgreSQL ``pgcrypto``
(``crypt(password, gen_salt('bf'))``).

Backend
-------

.. code-block:: bash

   cd backend
   python -m venv .venv
   .venv\Scripts\activate
   pip install -r requirements.txt

   # from the repository root:
   uvicorn backend.main:app --reload --port 8000

* Swagger UI: http://localhost:8000/docs
* Health check: ``GET /health``

Environment variables are read from ``backend/.env``. See
:doc:`reference` for the full list. Minimal configuration for a connected
setup:

.. code-block:: ini

   DATABASE_URL=postgresql://postgres:123@127.0.0.1:5432/rag_db
   JWT_SECRET_KEY=change-me
   OPENROUTER_API_KEY=...
   LLM_PROVIDER=auto
   LLM_MODEL=qwen/qwen4-35b-a3b
   EMBEDDING_PROVIDER=openrouter
   EMBEDDING_MODEL=qwen/qwen3-embedding-8b
   EMBEDDING_DIMENSIONS=1024
   DECISION_ENABLED=auto
   DECISION_MODEL=typesafe/jev-1.14
   DECISION_THRESHOLD=0.5
   REWRITE_ENABLED=auto
   REWRITE_MODEL=qwen/qwen4-35b-a3b

.. warning::

   If ``EMBEDDING_PROVIDER=openrouter``, the ``chunks.embedding`` column must
   have 1024 dimensions (migration ``13_embedding_dimensions.sql``). The local
   ``sentence`` provider uses 384 dimensions. Existing vectors are deleted when
   the dimension changes, so every document must be reindexed afterwards.

Frontend
--------

.. code-block:: bash

   cd frontend
   npm install
   npm run dev

Open http://localhost:5173. Vite proxies ``/api/*`` to
``http://127.0.0.1:8000`` and strips the ``/api`` prefix.

Project layout
--------------

.. code-block:: text

   backend/
     main.py                  FastAPI assembly: CORS, routers, /health
     app/
       config.py              environment settings
       db.py                  PostgreSQL helpers
       deps.py                get_db, JWT, current_user / require_admin
       schemas.py             Pydantic contracts
       routers/               auth, users, documents, ingestion, chat, histories
       services/              documents.py, ingestion.py
       rag/                   graph, chat_graph, decision, rewrite, store, llm, ...
     tests/                   pytest suite
   database/                  SQL schema, migrations and seed scripts
   frontend/                  React + Vite application
   pdf/                       uploaded PDF files: pdf/<sha256>.pdf
   docs/                      this Sphinx documentation + UML diagrams
   evaluation/                DeepEval benchmark and results
   Rapport/                   LaTeX project report
