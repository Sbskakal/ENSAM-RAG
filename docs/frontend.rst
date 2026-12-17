Frontend
========

React 19 + Vite + Tailwind CSS application in ``frontend/``.

Structure
---------

===========================================  =====================================================
File                                         Role
===========================================  =====================================================
``src/api/client.js``                        Fetch wrapper for every backend endpoint, JWT header,
                                             SSE parser (``askAssistantStream``)
``src/context/AuthContext.jsx``              Login/logout, session persisted in ``localStorage``
                                             under ``rag_session_v2``
``src/pages/LoginPage.jsx``                  Login form
``src/pages/ChatPage.jsx``                   Conversations, streaming chat, citations, editing
``src/pages/DashboardPage.jsx``,             Admin dashboard, users, documents, settings pages
``src/pages/DashboardPages.jsx``,
``src/pages/UsersPage.jsx``,
``src/pages/DocumentsPage.jsx``,
``src/pages/SettingsPage.jsx``
``src/components/WelcomeBanner.jsx``         Dashboard banner
``src/components/ui.jsx``                    Brand, buttons and shared UI primitives
``src/components/AdminShell.jsx``            Admin layout and navigation
===========================================  =====================================================

Chat page behaviour
-------------------

Sending a message:

1. Ignore empty text or a send already in progress.
2. Append a temporary human message and an empty streaming AI bubble.
3. Call ``POST /chat/stream`` with the last 10 messages as history.
4. On ``start``: replace the temporary human message with the saved DB row.
5. On ``token``: append deltas to the AI bubble.
6. On ``done``: cache ``results`` in an in-memory ``retrievalCache``, refresh
   the sidebar histories, navigate to ``/chat/{history_id}`` if a new history
   was created, and replace temporary messages with the saved messages
   (including the citation).
7. On ``error``: show the error; if ``answer_message`` is present, display the
   saved interrupted answer.
8. If the stream request throws (excluding cancel and 401), fall back to
   ``POST /chat``. A 401 logs out and redirects to ``/login``.

Citations and sources:

* ``CitationCard`` renders ``message.citation`` (document name, filière,
  encadrant, page) provided by the backend join; it survives a page refresh.
* ``SourceGrid`` renders ``message.retrieval`` (retrieved chunks). These are
  kept only in the in-memory ``retrievalCache`` and are lost on a full reload.

Admin pages
-----------

* Dashboard with counts.
* Users CRUD.
* Documents: list/search, upload single/bulk with auto/manual metadata,
  download/replace/delete PDF, reindex and status polling.
* Settings: application information.

Vite proxies ``/api/*`` to ``http://127.0.0.1:8000`` and strips the ``/api``
prefix (see ``frontend/vite.config.js``).
