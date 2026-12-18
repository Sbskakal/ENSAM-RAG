Architecture
============

Couches
-------

.. code-block:: text

   +-----------------------+       +------------------------+       +----------------------+
   | Frontend React        | HTTP  | Backend FastAPI        | SQL   | PostgreSQL 18        |
   | Vite :5173            | ----> | uvicorn :8000          | ----> | + pgvector (rag_db)  |
   | proxy /api/*          | /api  | routeurs + services    |       |                      |
   +-----------------------+       +------------------------+       +----------------------+
                                           |      |
                                           |      +-----------------------------------+
                                           | HTTPS                                    |
                                           v                                          v
                              +-----------------------------+              +---------------------+
                              | API OpenRouter              |              | Disque : pdf/<sha>.pdf |
                              | LLM chat, embeddings, Jev   |              +---------------------+
                              +-----------------------------+

Le backend est le seul composant qui communique avec PostgreSQL, le disque et
les services externes.

Modules du backend
------------------

========================================  ===============================================================
Module                                    Responsabilité
========================================  ===============================================================
``backend/main.py``                       Application FastAPI, CORS, enregistrement des routeurs, ``GET /health``
``app/config.py``                         Paramètres d'environnement et valeurs par défaut
``app/db.py``                             Gestionnaire de contexte de connexion et utilitaires documents
``app/deps.py``                           ``get_db``, création/décodage JWT, ``get_current_user``,
                                          ``require_admin``
``app/schemas.py``                        Modèles Pydantic de requête/réponse
``app/routers/auth.py``                   ``POST /login``, ``GET /me``
``app/routers/users.py``                  CRUD des utilisateurs (admin)
``app/routers/documents.py``              CRUD documents (admin), ``POST /add``, ``/add/bulk``,
                                          téléversement/téléchargement/remplacement/suppression de fichier
``app/routers/ingestion.py``              ``POST /documents``, statut, réindexation, métadonnées, suppression
``app/routers/chat.py``                   ``POST /chat``, ``POST /chat/stream`` (SSE)
``app/routers/histories.py``              Points d'accès historique et messages, nettoyage des citations orphelines
``app/services/documents.py``             Validation PDF, stockage disque, enregistrement, suppression
``app/services/ingestion.py``             Exécute le graphe d'ingestion, met à jour les statuts des documents
``app/rag/graph.py``                      Graphe d'ingestion LangGraph (PDF -> morceaux -> pgvector)
``app/rag/chat_graph.py``                 Graphe de décision de chat LangGraph
``app/rag/decision.py``                   Client Jev : judge, grade, classify_filiere
``app/rag/rewrite.py``                    Prompt de réécriture, validation de la charge utile
``app/rag/store.py``                      Requêtes ``chunks`` (pgvector) et recherche SQL sur les métadonnées
``app/rag/llm.py``                        Fournisseurs LLM (OpenRouter / DeepSeek / fake)
``app/rag/embeddings.py``                 Fournisseurs d'embeddings (sentence, openrouter, fake)
``app/rag/chat.py``                       Prompt système de réponse, génération, messages d'abstention
``app/rag/metadata.py``                   Utilitaires de validation/fusion des métadonnées
``app/rag/validation.py``                 Validation PDF par octets magiques/taille
========================================  ===============================================================

Cycle de vie d'une requête
--------------------------

1. Le navigateur envoie chaque requête vers ``/api/<path>``. Le serveur de
   développement Vite la redirige vers FastAPI et retire le préfixe.
2. FastAPI valide le corps avec les modèles Pydantic.
3. Les routes protégées résolvent l'utilisateur courant à partir du jeton
   porteur ``Authorization`` (``get_current_user``). Les routes d'administration
   vérifient en plus le rôle (``require_admin``).
4. Les routeurs appellent des services ou des modules RAG ; l'accès à la base
   utilise des connexions psycopg de courte durée (``with connection(...)``
   valide la transaction en cas de succès).
5. Les réponses sont renvoyées en JSON, avec des statuts 204/202 selon le cas,
   ou sous forme de flux Server-Sent Events pour ``POST /chat/stream``.

Deux workflows
--------------

Ingestion des documents
   L'administrateur téléverse un PDF (``POST /add``, ``POST /add/bulk`` ou
   ``POST /documents``). Le fichier est validé, dédupliqué par SHA-256,
   enregistré sur disque et déclaré dans ``documents``. L'indexation exécute
   le graphe d'ingestion LangGraph : hachage, extraction de texte/OCR,
   proposition de métadonnées, classification de filière par Jev, découpage
   et calcul des embeddings dans ``chunks``.
   Détails : :doc:`ingestion`.

Conversation
   L'utilisateur envoie une question à ``POST /chat/stream``. Le graphe de
   décision LangGraph exécute guard -> judge Jev -> reformulation -> recherche
   (vectorielle ou métadonnées) -> grade Jev -> génération, puis enregistre la
   citation et le message IA.
   Détails : :doc:`chat`.
