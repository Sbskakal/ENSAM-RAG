Référence API
=============

Tous les points d'accès renvoient du JSON sauf mention contraire. Les points
d'accès protégés attendent ``Authorization: Bearer <jwt>``. Les points d'accès
d'administration exigent ``role == "admin"``.

Authentification
----------------

``POST /login``
    Corps : ``{email, password}``. Renvoie ``{access_token, token_type, user}``.
    401 si les identifiants sont invalides.

``GET /me``
    Renvoie le profil de l'utilisateur authentifié.

Chat
----

``POST /chat``
    Corps : ``{message, history_id?, top_k?, history?, mode?}``.
    Renvoie ``ChatAnswerResponse`` avec ``answer``, ``results``,
    ``history_id``, ``user_message``, ``answer_message`` (avec ``citation``),
    ``route``, ``standalone_query``, ``sufficient``, ``model``.
    404 si ``history_id`` inconnu ou non possédé ; 422 si le message est vide ;
    503 en cas d'échec de la recherche ou de la génération.

``POST /chat/stream``
    Même corps. Renvoie ``text/event-stream`` avec les événements décrits dans
    :doc:`chat`.

Conversations
-------------

``GET /history``
    Liste les conversations de l'utilisateur courant, les plus récentes en
    premier.

``POST /history``
    Crée une conversation vide (201). Corps facultatif ``{titre}``.

``PATCH /history/{history_id}``
    Renomme une conversation. Corps ``{titre}`` (non vide). 404 si elle
    n'appartient pas à l'utilisateur.

``DELETE /history/{history_id}``
    204. Supprime l'historique (les messages en cascade) et les citations
    orphelines.

``GET /history/{history_id}/messages``
    Liste les messages par ordre chronologique, chacun avec son objet
    ``citation`` joint ou ``null``.

``GET /messages?history_id=...``
    Alias pour lister les messages via un paramètre de requête.

``PATCH /messages/{message_id}``
    Modifie un message humain. Corps ``{message}``. Supprime tous les messages
    suivants du même historique et les citations orphelines. Renvoie la liste
    des messages restants. 422 si la cible n'est pas un message humain ou si le
    texte est vide.

``DELETE /messages/{message_id}``
    204. Supprime le message et tous les messages suivants de l'historique ;
    nettoie les citations orphelines.

Administration des utilisateurs
-------------------------------

``GET /admin/users``, ``POST /admin/users``, ``GET/PATCH/DELETE /admin/users/{id}``
    Gestion des utilisateurs (recherche prise en charge sur le point d'accès
    de liste).

Administration des documents et téléversements
----------------------------------------------

``GET /admin/documents``
    Liste/recherche des documents.

``POST /admin/documents``
    Crée un document de métadonnées seul (sans PDF).

``GET/PATCH/DELETE /admin/documents/{id}``
    Lire, mettre à jour les champs de métadonnées ou supprimer un document.

``GET /admin/documents/{id}/file``
    Télécharge le PDF stocké.

``PUT /admin/documents/{id}/file``
    Remplace/associe le PDF (validé, dédupliqué par SHA-256).

``DELETE /admin/documents/{id}/file``
    Supprime le PDF stocké tout en conservant les métadonnées du document.

``POST /add``
    Téléversement multipart (admin) : ``file``, facultatifs ``name``,
    ``filiere``, ``encadrant``, ``author``, ``year``, ``company``,
    ``metadata_mode`` (``auto``/``manual``), ``status``. Renvoie le document
    créé (201).

``POST /add/bulk``
    Multipart avec plusieurs ``files``. Toujours en métadonnées automatiques.
    Renvoie ``{ids, status, rejected}`` (202).

Ingestion
---------

``POST /documents``
    Téléversement multipart avec ``files`` et ``metadata_mode`` ; enregistre
    les documents et planifie leur traitement en arrière-plan. Renvoie
    ``{ids, status, rejected}`` (202).

``GET /documents/{id}/status``
    Renvoie ``id, name, status, status_detail, file_path, sha256``.

``POST /documents/{id}/reindex``
    Supprime les morceaux existants et relance l'ingestion en arrière-plan
    (202).

``PATCH /documents/{id}/metadata``
    Met à jour les champs de métadonnées autorisés sur la ligne du document.

``DELETE /documents/{id}``
    Supprime les morceaux, la ligne document et le PDF stocké (204).
