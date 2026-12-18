Référence
=========

Variables d'environnement
-------------------------

.. list-table::
   :header-rows: 1

   * - Variable
     - Valeur par défaut / signification
   * - ``DATABASE_URL``
     - ``postgresql://postgres:123@127.0.0.1:5432/rag_db``
   * - ``JWT_SECRET_KEY``
     - clé de signature JWT HS256 (à changer en production)
   * - ``ACCESS_TOKEN_EXPIRE_MINUTES``
     - 1440 (24 heures)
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
     - modèle sentence-transformers ou ``qwen/qwen3-embedding-8b``
   * - ``EMBEDDING_DIMENSIONS``
     - 384 (sentence) / 1024 (openrouter)
   * - ``EMBEDDING_BASE_URL``
     - URL de base OpenRouter pour le fournisseur openrouter
   * - ``EMBEDDING_API_KEY``
     - vaut par défaut la clé OpenRouter
   * - ``LLM_PROVIDER``
     - ``auto`` (openrouter si une clé est présente, sinon deepseek, sinon fake)
   * - ``LLM_MODEL``
     - ``qwen/qwen4-35b-a3b`` (OpenRouter) ou ``deepseek-chat``
   * - ``LLM_BASE_URL``
     - URL de base du fournisseur
   * - ``OPENROUTER_API_KEY``
     - clé OpenRouter
   * - ``DEEPSEEK_API_KEY``
     - clé DeepSeek
   * - ``DECISION_ENABLED``
     - ``auto`` (activé lorsqu'une clé OpenRouter est présente)
   * - ``DECISION_MODEL``
     - ``typesafe/jev-1.14``
   * - ``DECISION_API_KEY``
     - vaut par défaut la clé OpenRouter
   * - ``DECISION_BASE_URL``
     - ``https://openrouter.ai/api/alpha/decisions``
   * - ``DECISION_TIMEOUT``
     - 3,0 secondes par tentative
   * - ``DECISION_THRESHOLD``
     - 0,5 (seuil de pertinence des passages)
   * - ``REWRITE_ENABLED``
     - ``auto`` (activé lorsqu'une clé de fournisseur de chat existe)
   * - ``REWRITE_MODEL``
     - vaut par défaut ``LLM_MODEL``

Chemins de code clés
--------------------

Chat
    ``routers/chat.py`` -> ``rag/chat_graph.py`` -> ``rag/decision.py`` /
    ``rag/rewrite.py`` / ``rag/store.py`` / ``rag/chat.py``.

Ingestion
    ``routers/documents.py`` / ``routers/ingestion.py`` ->
    ``services/documents.py`` / ``services/ingestion.py`` -> ``rag/graph.py``
    -> ``rag/store.py`` / ``rag/llm.py`` / ``rag/decision.py``.

Conversations
    ``routers/histories.py`` avec ``_drop_orphan_citations``.

Sécurité
    ``deps.py`` pour le JWT et les vérifications de rôle ; ``routers/auth.py``
    pour la connexion.

Glossaire
---------

Morceau (chunk)
    Un extrait d'une page PDF (<= 1000 caractères, chevauchement 150), stocké
    avec un numéro de page en base 1 et un vecteur d'embedding dans
    ``chunks``.

Citation
    Une ligne de ``citation`` créée à partir du résultat de recherche choisi ;
    référencée par ``messages.meta_data`` et affichée sous forme de carte de
    citation dans l'interface.

Jev
    Modèle de décisions typées (``typesafe/jev-1.14``) répondant aux questions
    ``noul`` (probabilité) et ``choice``. Utilisé pour le judge, la notation et
    la classification de filière.

Route métadonnées
    Recherche SQL exacte sur ``documents`` déclenchée lorsque la reformulation
    a extrait un filtre explicite ``filiere``, ``encadrant`` ou ``author``.

Route RAG
    Recherche vectorielle sémantique sur ``chunks`` utilisant la distance
    cosinus pgvector.
