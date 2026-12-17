RAG ENSAM Université
====================

**RAG ENSAM Université** is a Retrieval-Augmented Generation (RAG) assistant
over a corpus of university research papers and theses. It ingests PDFs into
PostgreSQL + pgvector, answers questions with grounded citations, and uses the
Jev decision model for typed classification decisions.

The stack:

* **Frontend**: React 19, Vite, Tailwind CSS (``frontend/``).
* **Backend**: FastAPI, Pydantic, LangGraph (``backend/``).
* **Database**: PostgreSQL 18 + pgvector (``rag_db``).
* **External services**: OpenRouter — chat LLM, embeddings, Jev Decisions API.
* **Files**: PDFs stored on disk at ``pdf/<sha256>.pdf``.

Quick start
-----------

.. code-block:: bash

   # 1. Start PostgreSQL 18 + pgvector (Docker), then load schema
   docker run -d --name my-postgres \
     -e POSTGRES_PASSWORD=123 -p 5432:5432 \
     -v "$PWD/bd:/var/lib/postgresql" \
     pgvector/pgvector:pg18

   # 2. Backend
   cd backend
   python -m venv .venv
   .venv\Scripts\activate            # Windows (source .venv/bin/activate on Linux/macOS)
   pip install -r requirements.txt
   uvicorn backend.main:app --reload --port 8000   # from repo root

   # 3. Frontend
   cd frontend
   npm install
   npm run dev

See :doc:`installation` for the full setup, database migrations and
environment variables.

Documentation map
-----------------

.. toctree::
   :maxdepth: 2
   :caption: Contents

   installation
   architecture
   database
   ingestion
   chat
   api
   frontend
   security
   testing
   evaluation
   reference

Building these docs locally
---------------------------

.. code-block:: bash

   pip install -r docs/requirements.txt
   sphinx-build -b html docs docs/_build/html

The HTML output is written to ``docs/_build/html/index.html``. The repository
includes a ``.readthedocs.yaml`` configuration for the Read the Docs hosting
service.

Indices and tables
------------------

* :ref:`genindex`
* :ref:`search`
