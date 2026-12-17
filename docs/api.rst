API Reference
=============

All endpoints return JSON unless noted. Protected endpoints expect
``Authorization: Bearer <jwt>``. Admin endpoints require ``role == "admin"``.

Authentication
--------------

``POST /login``
    Body: ``{email, password}``. Returns ``{access_token, token_type, user}``.
    401 on invalid credentials.

``GET /me``
    Returns the authenticated user profile.

Chat
----

``POST /chat``
    Body: ``{message, history_id?, top_k?, history?, mode?}``.
    Returns ``ChatAnswerResponse`` with ``answer``, ``results``,
    ``history_id``, ``user_message``, ``answer_message`` (with ``citation``),
    ``route``, ``standalone_query``, ``sufficient``, ``model``.
    404 unknown/unowned ``history_id``; 422 empty message; 503 retrieval or
    generation failure.

``POST /chat/stream``
    Same body. Returns ``text/event-stream`` with events described in
    :doc:`chat`.

Conversations
-------------

``GET /history``
    List the current user's conversations, newest first.

``POST /history``
    Create an empty conversation (201). Optional body ``{titre}``.

``PATCH /history/{history_id}``
    Rename a conversation. Body ``{titre}`` (non-empty). 404 if not owned.

``DELETE /history/{history_id}``
    204. Deletes the history (messages cascade) and orphan citations.

``GET /history/{history_id}/messages``
    List messages chronologically, each with its joined ``citation`` object
    or ``null``.

``GET /messages?history_id=...``
    Alias for listing messages by query parameter.

``PATCH /messages/{message_id}``
    Edit a human message. Body ``{message}``. Deletes every later message in
    the same history and orphan citations. Returns the remaining message list.
    422 if the target is not a human message or the text is empty.

``DELETE /messages/{message_id}``
    204. Deletes the message and every later message in the history; cleans
    orphan citations.

Admin users
-----------

``GET /admin/users``, ``POST /admin/users``, ``GET/PATCH/DELETE /admin/users/{id}``
    User management (search query supported on the list endpoint).

Admin documents and uploads
---------------------------

``GET /admin/documents``
    List/search documents.

``POST /admin/documents``
    Create a metadata-only document (no PDF).

``GET/PATCH/DELETE /admin/documents/{id}``
    Read, update metadata fields, or delete a document.

``GET /admin/documents/{id}/file``
    Download the stored PDF.

``PUT /admin/documents/{id}/file``
    Replace/attach the PDF (validated, deduplicated by SHA-256).

``DELETE /admin/documents/{id}/file``
    Remove the stored PDF while keeping the document metadata.

``POST /add``
    Multipart upload (admin): ``file``, optional ``name``, ``filiere``,
    ``encadrant``, ``author``, ``year``, ``company``, ``metadata_mode``
    (``auto``/``manual``), ``status``. Returns the created document (201).

``POST /add/bulk``
    Multipart with several ``files``. Always automatic metadata. Returns
    ``{ids, status, rejected}`` (202).

Ingestion
---------

``POST /documents``
    Multipart upload with ``files`` and ``metadata_mode``; registers documents
    and schedules background processing. Returns ``{ids, status, rejected}``
    (202).

``GET /documents/{id}/status``
    Returns ``id, name, status, status_detail, file_path, sha256``.

``POST /documents/{id}/reindex``
    Delete existing chunks and rerun ingestion in the background (202).

``PATCH /documents/{id}/metadata``
    Update allowed metadata fields on the document row.

``DELETE /documents/{id}``
    Delete chunks, document row and stored PDF (204).
