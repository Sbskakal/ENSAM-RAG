Frontend
========

Application React 19 + Vite + Tailwind CSS dans ``frontend/``.

Structure
---------

===========================================  =====================================================
Fichier                                      Rôle
===========================================  =====================================================
``src/api/client.js``                        Enveloppe fetch pour chaque point d'accès du backend,
                                             en-tête JWT, analyseur SSE (``askAssistantStream``)
``src/context/AuthContext.jsx``              Connexion/déconnexion, session conservée dans
                                             ``localStorage`` sous ``rag_session_v2``
``src/pages/LoginPage.jsx``                  Formulaire de connexion
``src/pages/ChatPage.jsx``                   Conversations, chat en flux, citations, édition
``src/pages/DashboardPage.jsx``,             Tableau de bord admin, pages utilisateurs, documents,
``src/pages/DashboardPages.jsx``,            paramètres
``src/pages/UsersPage.jsx``,
``src/pages/DocumentsPage.jsx``,
``src/pages/SettingsPage.jsx``
``src/components/WelcomeBanner.jsx``         Bannière du tableau de bord
``src/components/ui.jsx``                    Marque, boutons et primitives d'interface partagées
``src/components/AdminShell.jsx``            Mise en page et navigation d'administration
===========================================  =====================================================

Comportement de la page de chat
-------------------------------

Envoi d'un message :

1. Ignorer un texte vide ou un envoi déjà en cours.
2. Ajouter un message humain temporaire et une bulle IA vide en cours de flux.
3. Appeler ``POST /chat/stream`` avec les 10 derniers messages comme
   historique.
4. Sur ``start`` : remplacer le message humain temporaire par la ligne
   enregistrée en base.
5. Sur ``token`` : ajouter les deltas à la bulle IA.
6. Sur ``done`` : mettre en cache ``results`` dans un ``retrievalCache`` en
   mémoire, rafraîchir les historiques de la barre latérale, naviguer vers
   ``/chat/{history_id}`` si un nouvel historique a été créé, et remplacer les
   messages temporaires par les messages sauvegardés (citation incluse).
7. Sur ``error`` : afficher l'erreur ; si ``answer_message`` est présent,
   afficher la réponse interrompue sauvegardée.
8. Si la requête de flux lève une exception (hors annulation et 401), revenir
   à ``POST /chat``. Un 401 déconnecte et redirige vers ``/login``.

Citations et sources :

* ``CitationCard`` affiche ``message.citation`` (nom du document, filière,
  encadrant, page) fourni par la jointure du backend ; il survit à un
  rafraîchissement de la page.
* ``SourceGrid`` affiche ``message.retrieval`` (les morceaux récupérés). Ceux-ci
  ne sont conservés que dans le ``retrievalCache`` en mémoire et sont perdus
  lors d'un rechargement complet.

Pages d'administration
----------------------

* Tableau de bord avec compteurs.
* CRUD des utilisateurs.
* Documents : liste/recherche, téléversement simple/multiple avec métadonnées
  auto/manual, téléchargement/remplacement/suppression du PDF, réindexation et
  suivi du statut.
* Paramètres : informations sur l'application.

Vite redirige ``/api/*`` vers ``http://127.0.0.1:8000`` et retire le préfixe
``/api`` (voir ``frontend/vite.config.js``).
