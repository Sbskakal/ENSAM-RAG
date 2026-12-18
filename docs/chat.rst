Chat et RAG
===========

Deux points d'accès partagent le même pipeline de décision :

* ``POST /chat`` — réponse JSON synchrone (solution de repli pour les
  clients).
* ``POST /chat/stream`` — Server-Sent Events (utilisé par l'interface).

Corps de la requête (``ChatRequest``) : ``message`` (obligatoire),
``history_id``, ``top_k`` (10 par défaut, borné à 1..10), ``history`` (liste
facultative de tours ``{sender, message}``), ``mode`` (``auto`` par défaut,
``baseline``, ``decision``). ``mode="baseline"`` court-circuite toute la
logique de décision : recherche vectorielle -> génération -> citation du
premier résultat.

Graphe de décision (``rag/chat_graph.py``)
------------------------------------------

.. code-block:: text

   START
     -> guard (regex ancrée de salutation)
        -> salutation : smalltalk -> END
        -> sinon :
           judge (UNE requête Jev Decisions, trois questions noul)
             - needs_context   : dépend des tours précédents ?
             - conversational  : purement salutation/remerciement/acquiescement ?
             - metadata_query  : demande des métadonnées de la base (liste/compte/filtre
                                 par filière, encadrant, auteur, année, entreprise) ?
           -> conversational : smalltalk -> END
           -> sinon : prepare (reformulation + filtres)
                should_rewrite = rewrite_enabled AND rewrite_llm
                                 AND (metadata_query
                                      OR (historique non vide AND needs_context))
                SI should_rewrite :
                    LLM de reformulation -> JSON {query, filiere, year, encadrant, author}
                    (JSON invalide/erreur -> message brut, aucun filtre)
                SINON : message brut, aucun filtre
                filtres = champs non nuls
                route = "metadata" si filtres contient filiere|encadrant|author
                        sinon "rag"
                -> route "metadata" : recherche SQL sur documents -> génération
                -> route "rag" : top-k morceaux pgvector -> grade (Jev)

   grade (Jev, route rag uniquement)
     - pertinence par passage passage_1..N (noul, seuil 0,5)
     - choix de la citation (passage_i ou none)
     - aucun passage pertinent -> abstention (NO_CONTEXT_ANSWER), aucune citation
     - Jev indisponible -> conserver tous les passages, sufficient=true, citation=0
     - sufficient -> sous-ensemble pertinent + citation_index

   generate
     - graphe complet (generate=True) : réponse LLM à partir des passages pertinents
     - graphe de planification en flux (generate=False) : renvoie les résultats + une
       réponse planifiée (smalltalk/abstain en ont déjà une) ; sinon le point d'accès
       diffuse lui-même les jetons du LLM de chat

   persistance citation + message IA -> événement done

Garde de salutation
~~~~~~~~~~~~~~~~~~~

Une regex stricte reconnaît les messages composés uniquement de jetons de
salutation/remerciement (``bonjour``, ``merci``, ``ok``, ``hello``,
``thank you``...). Une salutation suivie d'une vraie question n'est pas du
small talk.

Judge Jev
~~~~~~~~~

``JevDecisionClient.judge`` (``rag/decision.py``) envoie une seule requête avec
``needs_context``, ``conversational`` et ``metadata_query``. Si Jev est
désactivé ou échoue, les valeurs par défaut sont ``needs_context=true``,
``conversational=false``, ``metadata_query=false`` (fail-open).

Noter que ``metadata_query`` déclenche uniquement l'étape de reformulation ;
elle ne route jamais directement vers SQL. Le routage dépend uniquement des
filtres extraits par la reformulation. Une année seule ne déclenche pas le
routage métadonnées.

Reformulation
~~~~~~~~~~~~~

Jev ne répond qu'à des questions typées ``noul``/``choice`` et ne peut pas
produire de texte libre ; c'est pourquoi ``rag/rewrite.py`` utilise le LLM de
chat habituel (``REWRITE_MODEL``) et demande un JSON strict avec les clés
``query, filiere, year, encadrant, author``. La requête est reformulée pour
être autonome (pronoms/ellipses résolus) ; les filtres ne doivent jamais
inventer une personne. Tout échec revient au message brut sans filtres.

Recherche
~~~~~~~~~

* **route rag** : ``store.query_chunks(query, n_results=top_k)`` calcule
  l'embedding de la requête, classe les morceaux par distance cosinus pgvector
  (``<=>``) et joint ``documents`` pour le titre, l'auteur, la filière,
  l'encadrant et la page.
* **route metadata** : ``store.search_documents(**filters)`` exécute du SQL
  exact sur ``documents`` (égalité de filière, ILIKE sur encadrant/auteur,
  année). Les résultats deviennent des morceaux citables via
  ``document_to_chunk`` (la page vaut ``None``).

Notation et citation
~~~~~~~~~~~~~~~~~~~~

``JevDecisionClient.grade`` envoie une requête demandant la pertinence de
``passage_1..N`` (``noul``, conservé si score >= ``DECISION_THRESHOLD``, 0,5
par défaut) et un choix ``citation``. Si le passage choisi est invalide ou vaut
``none``, le passage pertinent au meilleur score est cité. En cas d'échec de
Jev, tous les passages sont conservés et le premier est cité.

``_citation_from_results`` extrait les métadonnées du résultat choisi
(``document_id``, ``document1``, ``filiere``, ``encadrant``, ``page``) et
insère une ligne ``citation`` uniquement lorsque le résultat a un titre. Le
message IA stocke cet identifiant dans ``meta_data`` ; sinon ``meta_data``
vaut NULL.

Persistance
-----------

Flux (``POST /chat/stream``)
    Dans le générateur : créer l'historique si besoin, insérer le message
    humain, valider, émettre ``start`` ; émettre ``status(retrieving)`` ;
    exécuter le plan -> émettre ``meta`` ; émettre les événements
    status/token ; insérer la citation + le message IA, valider ; émettre
    ``done`` avec le message sauvegardé, la citation et les résultats. En cas
    d'exception ou de déconnexion du client avant l'enregistrement de la
    réponse, un message IA interrompu est inséré avec ``meta_data = NULL``
    (préserve l'alternance humain -> ia) et un événement ``error`` est émis
    lorsque c'est possible.

Non-flux (``POST /chat``)
    Même graphe avec ``generate=True`` ; ``_persist_exchange`` crée
    l'historique si besoin, insère la citation, le message humain et le
    message IA. La dépendance ``get_db`` valide en fin de requête réussie.

Événements SSE
~~~~~~~~~~~~~~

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

Historiques et suppression
--------------------------

``routers/histories.py`` assure le CRUD des historiques et des messages.
Modifier un message humain supprime tous les messages suivants de cet
historique ; supprimer un message supprime celui-ci et tous les messages qui
suivent. Ces deux opérations, ainsi que la suppression d'un historique,
appellent ``_drop_orphan_citations`` pour supprimer les citations qu'aucun
message ne référence plus.

Rafraîchir la page de chat appelle seulement ``GET /history/{id}/messages``
(lecture seule, ``LEFT JOIN citation``). Le cache en mémoire
``retrievalCache`` du frontend est perdu au rechargement, si bien que les
cartes de sources disparaissent ; le composant persistant ``CitationCard`` est
reconstruit à partir de la base de données dès que ``messages.meta_data`` est
défini.
