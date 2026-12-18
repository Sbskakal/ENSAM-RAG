Installation
============

Prérequis
---------

* Python 3.11+ (3.12/3.13 utilisés en développement).
* Node.js 18+ et npm.
* Docker avec l'image ``pgvector/pgvector:pg18``.
* Une clé API OpenRouter (pour le LLM de chat, les embeddings et Jev), ou une
  clé DeepSeek pour le LLM de chat. Un fournisseur ``fake`` existe pour les
  tests hors ligne.

Configuration de la base de données
-----------------------------------

Les données PostgreSQL locales se trouvent dans ``./bd`` ; les PDF téléversés
dans ``./pdf``.

.. code-block:: bash

   docker run -d --name my-postgres \
     -e POSTGRES_PASSWORD=123 -p 5432:5432 \
     -v "$PWD/bd:/var/lib/postgresql" \
     pgvector/pgvector:pg18

   # Si le conteneur est arrêté :
   docker start my-postgres

   # Base vierge :
   docker exec -i my-postgres psql -U postgres -v ON_ERROR_STOP=1 < database/01_create_database.sql
   docker exec -i my-postgres psql -U postgres -d rag_db -v ON_ERROR_STOP=1 < database/02_schema.sql
   docker exec -i my-postgres psql -U postgres -d rag_db -v ON_ERROR_STOP=1 < database/03_seed.sql
   docker exec -i my-postgres psql -U postgres -d rag_db -v ON_ERROR_STOP=1 < database/11_pgvector.sql

Comptes de démonstration
------------------------

.. list-table::
   :header-rows: 1

   * - Email
     - Mot de passe
     - Rôle
   * - ``admin@ensam.edu.ma``
     - ``admin123``
     - admin
   * - ``user@ensam.edu.ma``
     - ``user123``
     - user
   * - ``lina@ensam.edu.ma``
     - ``lina123``
     - user

Les mots de passe sont stockés sous forme de hachages bcrypt produits par
``pgcrypto`` de PostgreSQL (``crypt(password, gen_salt('bf'))``).

Backend
-------

.. code-block:: bash

   cd backend
   python -m venv .venv
   .venv\Scripts\activate
   pip install -r requirements.txt

   # depuis la racine du dépôt :
   uvicorn backend.main:app --reload --port 8000

* Interface Swagger : http://localhost:8000/docs
* Vérification de santé : ``GET /health``

Les variables d'environnement sont lues depuis ``backend/.env``. Voir
:doc:`reference` pour la liste complète. Configuration minimale pour un
ensemble connecté :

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

   Si ``EMBEDDING_PROVIDER=openrouter``, la colonne ``chunks.embedding`` doit
   avoir 1024 dimensions (migration ``13_embedding_dimensions.sql``). Le
   fournisseur local ``sentence`` utilise 384 dimensions. Les vecteurs
   existants sont supprimés lorsque la dimension change, donc chaque document
   doit être réindexé ensuite.

Frontend
--------

.. code-block:: bash

   cd frontend
   npm install
   npm run dev

Ouvrir http://localhost:5173. Vite redirige ``/api/*`` vers
``http://127.0.0.1:8000`` et retire le préfixe ``/api``.

Arborescence du projet
----------------------

.. code-block:: text

   backend/
     main.py                  assemblage FastAPI : CORS, routeurs, /health
     app/
       config.py              paramètres d'environnement
       db.py                  utilitaires PostgreSQL
       deps.py                get_db, JWT, current_user / require_admin
       schemas.py             contrats Pydantic
       routers/               auth, users, documents, ingestion, chat, histories
       services/              documents.py, ingestion.py
       rag/                   graph, chat_graph, decision, rewrite, store, llm, ...
     tests/                   suite pytest
   database/                  schéma SQL, migrations et scripts de données initiales
   frontend/                  application React + Vite
   pdf/                       fichiers PDF téléversés : pdf/<sha256>.pdf
   docs/                      cette documentation Sphinx + diagrammes UML
   evaluation/                benchmark DeepEval et résultats
   Rapport/                   rapport de projet LaTeX
