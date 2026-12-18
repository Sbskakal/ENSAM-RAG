Résultats de l'évaluation
=========================

Les exécutions enregistrées utilisent le jeu de données
``ensam_rag_benchmark_30`` (20 cas évalués : avec réponse + abstention), le
seuil 0,7, le modèle juge Qwen et les embeddings ``qwen/qwen3-embedding-8b``
via OpenRouter.

Résultats globaux
-----------------

============================================  =============  ============
Métrique                                       top_k = 10     top_k = 6
============================================  =============  ============
``overall_accuracy``                          0.80           0.75
``abstention_accuracy``                       0.95           0.95
``retrieval_hit_at_k``                        0.875          0.8125
``retrieval_recall_at_k``                     0.7812         0.6875
``retrieval_mrr``                             0.6085         0.625
``retrieval_top1_hit``                        0.50           0.50
``graded_relevant_hit``                       0.875          0.8125
``citation_hit``                              0.6875         0.6875
``embedding_answer_similarity``               0.7397         0.7422
============================================  =============  ============

Métriques DeepEval (top_k = 10)
-------------------------------

============================================  ==============  ==========
Métrique                                       score moyen    taux de réussite
============================================  ==============  ==========
faithfulness                                   0.9905          1.00
contextual_precision                           0.762           0.75
contextual_recall                              0.8542          0.75
correctness                                    0.7135          0.75
============================================  ==============  ==========

Observations
------------

* Augmenter ``top_k`` de 6 à 10 améliore hit@k (0,8125 -> 0,875) et recall@k
  (0,6875 -> 0,7812) tandis que l'exactitude d'abstention reste à 0,95.
* Citation hit vaut 0,6875 dans les deux exécutions : le passage cité n'est pas
  toujours l'un des morceaux sources attendus, même lorsque le bon morceau est
  récupéré.
* Les résultats détaillés par cas sont stockés dans
  ``evaluation/results/rag_deepeval_results.json`` et
  ``evaluation/results/rag_deepeval_results_k6.json`` ; les rapports visuels
  sont ``rag_deepeval_results_report.html`` et ``.pdf``.
