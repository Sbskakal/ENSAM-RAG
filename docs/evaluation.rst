Evaluation results
==================

Recorded runs use the dataset ``ensam_rag_benchmark_30`` (20 evaluated cases:
answerable + abstention), threshold 0.7, Qwen judge model and
``qwen/qwen3-embedding-8b`` embeddings via OpenRouter.

Global results
--------------

============================================  =============  ============
Metric                                         top_k = 10     top_k = 6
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

DeepEval metrics (top_k = 10)
-----------------------------

============================================  ==============  ==========
Metric                                         mean score      pass rate
============================================  ==============  ==========
faithfulness                                   0.9905          1.00
contextual_precision                           0.762           0.75
contextual_recall                              0.8542          0.75
correctness                                    0.7135          0.75
============================================  ==============  ==========

Observations
------------

* Increasing ``top_k`` from 6 to 10 improves hit@k (0.8125 -> 0.875) and
  recall@k (0.6875 -> 0.7812) while abstention accuracy stays at 0.95.
* Citation hit is 0.6875 in both runs: the cited passage is not always one of
  the expected source chunks even when the right chunk is retrieved.
* Detailed per-case results are stored in
  ``evaluation/results/rag_deepeval_results.json`` and
  ``evaluation/results/rag_deepeval_results_k6.json``; visual reports are
  ``rag_deepeval_results_report.html`` and ``.pdf``.
