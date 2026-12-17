Chat and RAG
============

Two endpoints share the same decision pipeline:

* ``POST /chat`` — synchronous JSON response (fallback for clients).
* ``POST /chat/stream`` — Server-Sent Events (used by the UI).

Request body (``ChatRequest``): ``message`` (required), ``history_id``,
``top_k`` (default 10, clamped to 1..10), ``history`` (optional list of
``{sender, message}`` turns), ``mode`` (``auto`` default, ``baseline``,
``decision``). ``mode="baseline"`` bypasses all decision logic: vector search
-> generate -> cite the first result.

Decision graph (``rag/chat_graph.py``)
--------------------------------------

.. code-block:: text

   START
     -> guard (anchored greeting regex)
        -> greeting: smalltalk -> END
        -> otherwise:
           judge (ONE Jev Decisions request, three noul questions)
             - needs_context   : depends on previous turns?
             - conversational  : purely greeting/thanks/acknowledgment?
             - metadata_query  : asks for database metadata (list/count/filter
                                 by filiere, encadrant, author, year, company)?
           -> conversational: smalltalk -> END
           -> otherwise: prepare (rewrite + filters)
                should_rewrite = rewrite_enabled AND rewrite_llm
                                 AND (metadata_query
                                      OR (history non-empty AND needs_context))
                IF should_rewrite:
                    rewrite LLM -> JSON {query, filiere, year, encadrant, author}
                    (bad JSON/error -> raw message, no filters)
                ELSE: raw message, no filters
                filters = non-null fields
                route = "metadata" if filters has filiere|encadrant|author
                        else "rag"
                -> route "metadata": SQL search on documents -> generate
                -> route "rag": pgvector top-k chunks -> grade (Jev)

   grade (Jev, rag route only)
     - per-passage relevance passage_1..N (noul, threshold 0.5)
     - citation choice (passage_i or none)
     - no relevant passage -> abstain (NO_CONTEXT_ANSWER), no citation
     - Jev unavailable -> keep all passages, sufficient=true, citation=0
     - sufficient -> relevant subset + citation_index

   generate
     - full graph (generate=True): LLM answer from relevant passages
     - streaming plan graph (generate=False): returns results + planned answer
       (smalltalk/abstain already have one); otherwise the endpoint streams
       the chat LLM tokens itself

   persist citation + AI message -> done event

Greeting guard
~~~~~~~~~~~~~~

A strict regex matches messages made only of greeting/thanks tokens
(``bonjour``, ``merci``, ``ok``, ``hello``, ``thank you``...). A greeting
followed by a real question is not small talk.

Jev judge
~~~~~~~~~

``JevDecisionClient.judge`` (``rag/decision.py``) sends one request with
``needs_context``, ``conversational`` and ``metadata_query``. If Jev is
disabled or fails, defaults are ``needs_context=true``,
``conversational=false``, ``metadata_query=false`` (fail-open).

Note that ``metadata_query`` only triggers the rewrite step; it never routes
directly to SQL. Routing depends solely on the filters the rewrite extracts.
A year alone does not trigger metadata routing.

Rewrite
~~~~~~~

Jev only answers typed ``noul``/``choice`` questions and cannot write free
text, so ``rag/rewrite.py`` uses the regular chat LLM (``REWRITE_MODEL``) and
requests strict JSON with keys ``query, filiere, year, encadrant, author``.
The query is rewritten to stand alone (pronouns/ellipsis resolved); filters
must never invent a person. Any failure falls back to the raw message with no
filters.

Retrieval
~~~~~~~~~

* **rag route**: ``store.query_chunks(query, n_results=top_k)`` embeds the
  query, ranks chunks by pgvector cosine distance (``<=>``) and joins
  ``documents`` for title, author, filière, encadrant, page.
* **metadata route**: ``store.search_documents(**filters)`` runs exact SQL on
  ``documents`` (filière equality, ILIKE on encadrant/author, year). Results
  become citable chunks via ``document_to_chunk`` (page is ``None``).

Grading and citation
~~~~~~~~~~~~~~~~~~~~

``JevDecisionClient.grade`` sends one request asking ``passage_1..N``
relevance (``noul``, kept when score >= ``DECISION_THRESHOLD``, default 0.5)
and a ``citation`` choice. If the chosen passage is invalid or ``none``, the
highest-scoring relevant passage is cited. On Jev failure, all passages are
kept and the first is cited.

``_citation_from_results`` extracts metadata of the chosen result
(``document_id``, ``document1``, ``filiere``, ``encadrant``, ``page``) and
inserts a ``citation`` row only when the result has a title. The AI message
stores that id in ``meta_data``; otherwise ``meta_data`` is NULL.

Persistence
-----------

Streaming (``POST /chat/stream``)
    Inside the generator: create history if needed, insert the human message,
    commit, emit ``start``; emit ``status(retrieving)``; run plan -> emit
    ``meta``; emit status/token events; insert citation + AI message, commit;
    emit ``done`` with the saved message, citation and results. On exception
    or client disconnect before the reply is saved, an interrupted AI message
    is inserted with ``meta_data = NULL`` (preserves human -> ai alternation)
    and an ``error`` event is emitted when possible.

Non-streaming (``POST /chat``)
    Same graph with ``generate=True``; ``_persist_exchange`` creates history
    if needed, inserts citation, human message and AI message. The ``get_db``
    dependency commits on successful request completion.

SSE events
~~~~~~~~~~

``status``
    ``{stage: "retrieving" | "generating"}``
``start``
    ``{history_id, user_message, model}``
``meta``
    ``{route, standalone_query, sufficient}``
``token``
    ``{delta}``
``done``
    ``{history_id, answer, answer_message, user_message, results, route, standalone_query, sufficient, model}``
``error``
    ``{message, history_id?, answer_message?}``

Histories and deletion
----------------------

``routers/histories.py`` serves history/message CRUD. Editing a human message
deletes every later message in that history; deleting a message deletes it and
all following messages. Both operations, plus deleting a history, call
``_drop_orphan_citations`` to delete citations no message references anymore.

Refreshing the chat page only calls ``GET /history/{id}/messages`` (read-only,
``LEFT JOIN citation``). The in-memory ``retrievalCache`` in the frontend is
lost on reload, so source cards disappear; the persisted ``CitationCard`` is
rebuilt from the database whenever ``messages.meta_data`` is set.
