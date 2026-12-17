Security
========

Authentication (JWT)
--------------------

1. ``POST /login`` verifies the email/password in PostgreSQL with pgcrypto:
   ``WHERE lower(email)=lower(%s) AND password = crypt(%s, password)``.
2. ``create_access_token(user_id)`` signs a JWT (HS256) with payload
   ``{sub: str(user_id), iat, exp}``. Expiry defaults to 1440 minutes
   (``ACCESS_TOKEN_EXPIRE_MINUTES``).
3. The frontend stores the token in ``localStorage`` and sends
   ``Authorization: Bearer <token>`` on each request.
4. ``get_current_user`` decodes and verifies the token, then reloads the user
   row from ``users`` (so deleted users and role changes are effective
   immediately). Invalid/expired/malformed tokens and deleted users return 401.
5. ``require_admin`` calls ``get_current_user`` and returns 403 unless
   ``role == "admin"``.

The JWT is signed, not encrypted (its payload is readable). There is no
server-side revocation list: logout only clears client storage; a copied token
remains valid until ``exp`` unless the user is deleted or
``JWT_SECRET_KEY`` changes.

Authorization scope
-------------------

* Histories and messages are always checked against the authenticated user
  (unknown or foreign ids return 404).
* Admin-only area: ``/admin/users*``, ``/admin/documents*``, upload routes and
  ``/documents*`` ingestion routes.

Upload safety
-------------

* Size limit ``MAX_UPLOAD_MB`` (50 MB) enforced during upload reads and in the
  database check constraint.
* PDF magic bytes: ``%PDF-`` must be present in the first 1024 bytes.
* SHA-256 deduplication and ``UNIQUE(sha256)``.
* Atomic disk write to ``pdf/<sha256>.pdf`` (temporary file + rename).
* Stored paths are resolved and must stay inside ``pdf_dir`` (path traversal
  guard in ``resolve_stored_pdf`` / ``resolve_document_pdf``).

Prompt injection and LLM safety
-------------------------------

* The chat system prompt instructs the model to answer only from retrieved
  passages and treats retrieved text and history as untrusted data.
* During ingestion, the PDF excerpt sent to the metadata LLM is wrapped in
  ``<document>...</document>`` with an explicit instruction to ignore any
  instructions inside it.
* Jev returns typed decisions only; wrong decisions cost a rewrite or a worse
  query, not a refusal or arbitrary action.

SQL safety
----------

* All values are bound parameters (``%s``); dynamic SQL only interpolates fixed
  column fragments/whitelisted keys.
* Metadata updates filter fields through an allow-list.

Availability / fail-open
------------------------

* Jev outage: judge defaults (``needs_context=true``, ``conversational=false``,
  ``metadata_query=false``), grade keeps all passages (or citation 0).
* Metadata LLM failure: ingestion continues with existing/empty metadata.
* Rewrite failure: raw message is used, no filters.
