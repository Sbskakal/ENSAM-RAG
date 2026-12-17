Testing
========

Backend tests
-------------

.. code-block:: bash

   cd backend
   python -m pytest -q

The suite uses fake embeddings and fake LLMs; no PostgreSQL, network access or
model download is required for the unit tests. Coverage includes:

* ingestion graph: native PDF, scanned/OCR path, duplicate handling,
  idempotent reindex;
* chat prompt construction and answer generation fallbacks;
* PDF validation;
* metadata validation/merge helpers;
* Jev decision parsers (``gate_from_answers``, ``rewrite_from_payload``);
* chat graph behaviour: greeting regex, conversational small talk, rewrite
  triggering via ``needs_context`` and ``metadata_query``, metadata routing
  requiring explicit filters, abstention, citation index mapping and the
  planning graph.

Evaluation harness
------------------

The ``evaluation/`` folder contains a benchmark and a DeepEval runner:

* ``rag_test_set_50.json`` — 50-question test set with context, expected
  answers and expected source chunk ids.
* ``rag_benchmark.json`` — benchmark dataset (30 cases: 20 answerable and
  abstention cases).
* ``run_deepeval.py`` — runs the live chat graph for each case, computes
  deterministic retrieval metrics and DeepEval LLM-judge metrics.
* ``rag_report.py`` — renders an HTML/PDF visual report.
* ``results/`` — saved results for ``top_k=10`` and ``top_k=6``.

Deterministic metrics
---------------------

For each answerable case, let ``expected_set`` be its
``expected_source_ids``, ``raw_ids`` the chunks returned by retrieval in rank
order and ``relevant_ids`` the chunks kept after Jev grading.

``hit@k`` (``retrieval_hit_at_k``)
    ``True`` if any id in ``raw_ids[:k]`` is in ``expected_set``; averaged
    (rate) over answerable cases.

``recall@k`` (``retrieval_recall_at_k``)
    ``len(set(raw_ids) & expected_set) / len(expected_set)``; averaged
    (mean) over answerable cases.

``MRR`` (``retrieval_mrr``)
    ``1 / (rank of first expected hit)`` (1-based), or 0 if no hit; mean over
    answerable cases.

``top1_hit``
    ``raw_ids[0] in expected_set``; rate.

``graded_relevant_hit``
    some expected chunk survives Jev grading (present in ``relevant_ids``);
    rate.

``citation_hit``
    the actually cited chunk (``relevant_ids[citation_index]``) is an expected
    chunk; rate.

``abstention_accuracy``
    ``predicted_abstain == should_abstain``; rate across all cases.

``overall_accuracy`` ("Precision Global")
    rate of ``overall_pass``: for ``should_abstain`` cases, ``abstention_correct``;
    for answerable cases, DeepEval Correctness success **and** no predicted
    abstention.

``embedding_answer_similarity``
    cosine similarity between embeddings of the actual and expected answers
    (non-abstain cases).

DeepEval LLM-judge metrics (threshold 0.7, judge model Qwen via OpenRouter)
include ``correctness`` (GEval), ``faithfulness``, ``answer_relevancy``,
``contextual_precision``, ``contextual_recall`` and ``contextual_relevancy``.
