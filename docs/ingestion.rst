Ingestion
=========

L'ingestion comporte deux phases : **l'enregistrement** (sauvegarde du fichier
PDF + d'une ligne document) et **l'indexation** (exécution du graphe
d'ingestion LangGraph pour produire les morceaux et leurs embeddings).

Points d'accès de téléversement
-------------------------------

=================================  ===========================================================
Point d'accès                      Comportement
=================================  ===========================================================
``POST /add``                      Téléverse un PDF (admin). Prend en charge ``metadata_mode=auto|manual``,
                                   des champs de métadonnées facultatifs et ``status``. Enregistre
                                   uniquement le document ; le client appelle ensuite
                                   ``POST /documents/{id}/reindex``.
``POST /add/bulk``                 Téléverse plusieurs PDF, toujours en ``auto``. Enregistre les
                                   documents uniquement ; le client réindexe chaque identifiant accepté.
``POST /documents``                Téléverse un ou plusieurs PDF avec ``metadata_mode``. Enregistre
                                   les documents **et** planifie ``process_document`` comme tâche
                                   d'arrière-plan FastAPI. Plusieurs fichiers imposent ``auto``.
=================================  ===========================================================

Enregistrement
--------------

1. **Lire/valider le téléversement** (``services/documents.py``) : extension/type
   de contenu, contrôle de vacuité, limite de taille (``MAX_UPLOAD_MB``, 50 Mo
   par défaut).
2. **Valider les octets du PDF** (``rag/validation.py``) : l'en-tête ``%PDF-``
   doit apparaître dans les 1024 premiers octets ; calcul du SHA-256.
3. **Dédupliquer** : si un document de même ``sha256`` existe, renvoyer 409 avec
   l'identifiant du document existant. La contrainte ``UNIQUE(sha256)`` est
   une seconde barrière.
4. **Stocker le PDF** de façon atomique sous ``pdf/<sha256>.pdf``.
5. **Insérer la ligne document** avec ``status='waiting'``, ``metadata_mode``,
   ``file_path``, ``file_name``, ``file_size``, ``sha256``, ``uploaded_by``.

Modes de métadonnées
--------------------

``auto``
    Les champs de métadonnées manquants peuvent être complétés à partir du PDF
    par le graphe d'ingestion (proposition de métadonnées par LLM +
    classificateur de filière Jev).

``manual``
    Le nom, la filière, l'encadrant, l'auteur et l'année fournis par
    l'administrateur font foi ; le LLM ne les réécrit jamais, y compris lors
    d'une réindexation.

Le graphe d'ingestion
---------------------

``services/ingestion.py::process_document`` orchestre l'exécution ; le graphe
de ``rag/graph.py`` se contente de transformer un chemin de PDF en morceaux
indexés.

.. code-block:: text

   START
     -> hash_file
        -> doublon ? END
        -> sinon load_text
             -> moyenne caractères/page < 200 ? load_ocr -> propose_metadata
             -> sinon                            propose_metadata
             -> split -> index -> END

Nœuds
~~~~~

``hash_file``
    Recalcule le SHA-256 du fichier et vérifie ``store.has_sha256`` (présence
    dans ``chunks``). Un doublon termine le graphe et le statut du document
    devient ``error`` avec ``status_detail.stage = "duplicate"``.

``load_text``
    ``PyMuPDFLoader`` produit un document par page (métadonnées de page en base
    0). Les octets NUL sont remplacés par des espaces (le type text de
    PostgreSQL ne peut pas les stocker).

Détection des PDF numérisés
    Si le nombre moyen de caractères par page est inférieur à
    ``MIN_CHARS_PER_PAGE`` (200), le PDF est traité comme numérisé.

``load_ocr``
    Rend chaque page à 200 dpi avec PyMuPDF et exécute RapidOCR (CPU) sur
    l'image. Nécessite ``rapidocr-onnxruntime`` ; l'absence du paquet lève une
    erreur explicite.

``propose_metadata``
    Ignoré en mode ``manual``. En mode ``auto``, les 3 premières pages (6000
    caractères max) sont encadrées par ``<document>`` avec une consigne
    d'ignorer les instructions qui y figurent (garde contre l'injection de
    prompt). Le LLM est appelé en mode JSON et propose : ``title``, ``author``,
    ``year``, ``filiere``, ``encadrant``, ``company``, ``keywords``. En cas
    d'échec, il renvoie ``{}`` pour que l'ingestion se poursuive.

    Classification de filière (Jev) : un code/nom explicite de filière sur la
    page de garde l'emporte ; un signal biomédical fort renvoie ``UNKNOWN`` ;
    sinon une requête Jev demande ``biomedical`` (noul) et ``filiere`` (choix
    parmi les descriptions de filières). Une confiance inférieure à 0,6
    renvoie ``UNKNOWN``.

``split``
    ``RecursiveCharacterTextSplitter(chunk_size=1000, chunk_overlap=150)`` ;
    les numéros de page sont convertis en base 1 pour les citations.

``index``
    Si aucun morceau n'a été produit, les vecteurs obsolètes du document sont
    supprimés et ``n_chunks = 0``. Sinon les identifiants de morceaux sont
    ``"<document_id>:c:<i>"`` ; ``store.add_chunks`` calcule les embeddings des
    textes et, dans une seule transaction, supprime les morceaux précédents du
    document puis insère/remplace les nouvelles lignes.

``propose_metadata`` et ``index`` utilisent ``RetryPolicy(max_attempts=3)``.

Cycle de vie des statuts
------------------------

.. code-block:: text

   (insertion) -> waiting
   début process_document -> running
   n_chunks > 0 -> indexed
   doublon / aucun texte extractible / exception -> error
   reindex_document -> waiting -> running -> indexed | error

``process_document`` écrit ``running`` au démarrage, met à jour les
métadonnées si nécessaire, puis définit le statut final et ``status_detail``
(pages, morceaux, sha256, métadonnées, mode, horodatages ; en cas d'erreur :
étape et message). En cas d'exception, les vecteurs créés sont supprimés avant
de passer à ``error``. Seul ``reindex_document`` remet le statut à
``waiting``.

Réindexation, édition des métadonnées et suppression
----------------------------------------------------

* ``POST /documents/{id}/reindex`` : supprime les morceaux existants, statut
  -> waiting, relance tout le graphe (le mode auto repropose les métadonnées ;
  le mode manual non).
* ``PATCH /documents/{id}/metadata`` : met à jour uniquement les champs de
  document autorisés ; aucun nouveau calcul d'embedding n'est nécessaire car la
  recherche joint ``documents`` au moment de la requête.
* ``DELETE /documents/{id}`` : supprime les morceaux, la ligne document et le
  PDF stocké sur disque. Les citations conservent leur texte ; leur
  ``document_id`` devient NULL.
