Tests
=====

Tests du backend
----------------

.. code-block:: bash

   cd backend
   python -m pytest -q

La suite utilise des embeddings factices et des LLM factices ; aucun
PostgreSQL, accès réseau ni téléchargement de modèle n'est nécessaire pour les
tests unitaires. La couverture comprend :

* graphe d'ingestion : PDF natif, chemin numérisé/OCR, gestion des doublons,
  réindexation idempotente ;
* construction du prompt de chat et solutions de repli de génération de
  réponse ;
* validation PDF ;
* utilitaires de validation/fusion des métadonnées ;
* analyseurs de décisions Jev (``gate_from_answers``,
  ``rewrite_from_payload``) ;
* comportement du graphe de chat : regex de salutation, small talk
  conversationnel, déclenchement de la reformulation via ``needs_context`` et
  ``metadata_query``, routage métadonnées exigeant des filtres explicites,
  abstention, correspondance d'index de citation et graphe de planification.

Harnais d'évaluation
--------------------

Le dossier ``evaluation/`` contient un benchmark et un exécuteur DeepEval :

* ``rag_test_set_50.json`` — jeu de test de 50 questions avec contexte,
  réponses attendues et identifiants de morceaux sources attendus.
* ``rag_benchmark.json`` — jeu de données de benchmark (30 cas : 20 cas avec
  réponse et cas d'abstention).
* ``run_deepeval.py`` — exécute le graphe de chat réel pour chaque cas, calcule
  des métriques de recherche déterministes et des métriques DeepEval jugées par
  LLM.
* ``rag_report.py`` — génère un rapport visuel HTML/PDF.
* ``results/`` — résultats enregistrés pour ``top_k=10`` et ``top_k=6``.

Métriques déterministes
-----------------------

Pour chaque cas avec réponse, soit ``expected_set`` son
``expected_source_ids``, ``raw_ids`` les morceaux renvoyés par la recherche
dans l'ordre de classement et ``relevant_ids`` les morceaux conservés après la
notation Jev.

``hit@k`` (``retrieval_hit_at_k``)
    ``True`` si un identifiant de ``raw_ids[:k]`` appartient à
    ``expected_set`` ; moyenné (taux) sur les cas avec réponse.

``recall@k`` (``retrieval_recall_at_k``)
    ``len(set(raw_ids) & expected_set) / len(expected_set)`` ; moyenné
    (moyenne) sur les cas avec réponse.

``MRR`` (``retrieval_mrr``)
    ``1 / (rang de la première correspondance attendue)`` (base 1), ou 0 si
    aucune correspondance ; moyenne sur les cas avec réponse.

``top1_hit``
    ``raw_ids[0] in expected_set`` ; taux.

``graded_relevant_hit``
    un morceau attendu survit à la notation Jev (présent dans
    ``relevant_ids``) ; taux.

``citation_hit``
    le morceau réellement cité (``relevant_ids[citation_index]``) est un
    morceau attendu ; taux.

``abstention_accuracy``
    ``predicted_abstain == should_abstain`` ; taux sur tous les cas.

``overall_accuracy`` ("Precision Global")
    taux de ``overall_pass`` : pour les cas ``should_abstain``,
    ``abstention_correct`` ; pour les cas avec réponse, succès DeepEval
    Correctness **et** aucune abstention prédite.

``embedding_answer_similarity``
    similarité cosinus entre les embeddings des réponses réelle et attendue
    (cas sans abstention).

Les métriques DeepEval jugées par LLM (seuil 0,7, modèle juge Qwen via
OpenRouter) comprennent ``correctness`` (GEval), ``faithfulness``,
``answer_relevancy``, ``contextual_precision``, ``contextual_recall`` et
``contextual_relevancy``.
