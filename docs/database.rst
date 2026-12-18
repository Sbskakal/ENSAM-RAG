Base de données
===============

Base ``rag_db`` sur PostgreSQL 18 avec pgvector. Les fichiers de schéma se
trouvent dans ``database/`` (``02_schema.sql``, migrations, ``03_seed.sql``,
``11_pgvector.sql``).

Tables
------

``users``
    ``id``, ``name``, ``role`` (``admin``/``user``), ``email``, ``password``
    (hachage bcrypt), ``created_at``.

``documents``
    ``id``, ``name``, ``filiere`` (``filiere_enum``), ``encadrant``,
    ``author``, ``year``, ``company``, ``status`` (``document_status``),
    ``status_detail`` (JSONB), ``metadata_mode`` (``auto``/``manual``),
    ``keywords``, ``validated``, ``uploaded_by``, ``file_path``,
    ``file_name``, ``file_size``, ``sha256``, ``uploaded_at``.

``chunks``
    ``id`` (``"<document_id>:c:<n>"``), ``document_id`` (FK documents),
    ``page`` (base 1), ``content``, ``sha256``, ``embedding vector``,
    ``indexed_at``. Index HNSW cosinus.

``history``
    ``id``, ``titre``, ``creation_date``, ``user_id`` (FK users).

``messages``
    ``id``, ``id_history`` (FK history, cascade), ``date_creation``,
    ``message``, ``sender`` (``human``/``ai``), ``meta_data`` (FK citation,
    ``ON DELETE SET NULL``).

``citation``
    ``id``, ``document_id`` (FK documents, ``ON DELETE SET NULL``),
    ``document1`` (nom du document conservé pour l'affichage), ``filiere``,
    ``encadrant``, ``page``.

Énumérations
-------------

``filiere_enum``
    ``IATD``, ``GED``, ``CIVIL``, ``GEE``, ``GIP``, ``GI-ILSI``, ``GME``,
    ``GMP``, ``GMS``, ``GM-CISM``, ``UNKNOWN``.

``document_status``
    ``waiting``, ``running``, ``indexed``, ``error``.

Relations
---------

* Un utilisateur possède plusieurs historiques ; un historique contient
  plusieurs messages (supprimés en cascade).
* Un message IA pointe vers au plus une citation via ``messages.meta_data``.
* Une citation référence au plus un document ; ``document1`` conserve le
  titre si le document est supprimé ultérieurement.
* Un document possède plusieurs morceaux. Les métadonnées d'affichage des
  morceaux (titre, auteur, filière, encadrant) ne sont **pas** copiées dans
  ``chunks`` ; la recherche joint ``documents`` au moment de la requête, si
  bien que les modifications de métadonnées prennent effet immédiatement sans
  réindexation.

Nettoyage des citations
-----------------------

Les citations deviennent orphelines lorsque les messages qui les référencent
sont supprimés. L'utilitaire ``_drop_orphan_citations``
(``app/routers/histories.py``) supprime les lignes de ``citation`` qu'aucun
message ne référence plus. Il n'est appelé que par :

* ``DELETE /history/{id}``
* ``DELETE /messages/{id}``
* ``PATCH /messages/{id}`` (modifier un message humain supprime tous les
  messages suivants)

La lecture des messages (``GET /history/{id}/messages``) ne supprime jamais
rien.
