RAG ENSAM Université
====================

**RAG ENSAM Université** est un assistant de génération augmentée par
récupération (RAG) s'appuyant sur un corpus d'articles de recherche et de
thèses de l'université. Il ingère des PDF dans PostgreSQL + pgvector, répond
aux questions avec des citations vérifiables et utilise le modèle de décision
Jev pour des décisions de classification typées.

La pile technique :

* **Frontend** : React 19, Vite, Tailwind CSS (``frontend/``).
* **Backend** : FastAPI, Pydantic, LangGraph (``backend/``).
* **Base de données** : PostgreSQL 18 + pgvector (``rag_db``).
* **Services externes** : OpenRouter — LLM de chat, embeddings, API Jev
  Decisions.
* **Fichiers** : PDF stockés sur disque sous ``pdf/<sha256>.pdf``.

Démarrage rapide
----------------

.. code-block:: bash

   # 1. Démarrer PostgreSQL 18 + pgvector (Docker), puis charger le schéma
   docker run -d --name my-postgres \
     -e POSTGRES_PASSWORD=123 -p 5432:5432 \
     -v "$PWD/bd:/var/lib/postgresql" \
     pgvector/pgvector:pg18

   # 2. Backend
   cd backend
   python -m venv .venv
   .venv\Scripts\activate            # Windows (source .venv/bin/activate sous Linux/macOS)
   pip install -r requirements.txt
   uvicorn backend.main:app --reload --port 8000   # depuis la racine du dépôt

   # 3. Frontend
   cd frontend
   npm install
   npm run dev

Voir :doc:`installation` pour l'installation complète, les migrations de la
base de données et les variables d'environnement.

Plan de la documentation
------------------------

.. toctree::
   :maxdepth: 2
   :caption: Sommaire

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

Construire la documentation localement
--------------------------------------

.. code-block:: bash

   pip install -r docs/requirements.txt
   sphinx-build -b html docs docs/_build/html

La sortie HTML est écrite dans ``docs/_build/html/index.html``. Le dépôt
contient un fichier de configuration ``.readthedocs.yaml`` pour le service
d'hébergement Read the Docs.

Index et tables
---------------

* :ref:`genindex`
* :ref:`search`
