Sécurité
========

Authentification (JWT)
----------------------

1. ``POST /login`` vérifie le couple email/mot de passe dans PostgreSQL avec
   pgcrypto :
   ``WHERE lower(email)=lower(%s) AND password = crypt(%s, password)``.
2. ``create_access_token(user_id)`` signe un JWT (HS256) avec la charge utile
   ``{sub: str(user_id), iat, exp}``. L'expiration vaut 1440 minutes par défaut
   (``ACCESS_TOKEN_EXPIRE_MINUTES``).
3. Le frontend stocke le jeton dans ``localStorage`` et envoie
   ``Authorization: Bearer <token>`` à chaque requête.
4. ``get_current_user`` décode et vérifie le jeton, puis recharge la ligne
   utilisateur depuis ``users`` (ainsi les utilisateurs supprimés et les
   changements de rôle prennent effet immédiatement). Les jetons
   invalides/expirés/malformés et les utilisateurs supprimés renvoient 401.
5. ``require_admin`` appelle ``get_current_user`` et renvoie 403 sauf si
   ``role == "admin"``.

Le JWT est signé, pas chiffré (sa charge utile est lisible). Il n'existe pas de
liste de révocation côté serveur : la déconnexion efface seulement le stockage
client ; un jeton copié reste valide jusqu'à ``exp`` sauf si l'utilisateur est
supprimé ou si ``JWT_SECRET_KEY`` change.

Périmètre d'autorisation
------------------------

* Les historiques et messages sont toujours vérifiés par rapport à
  l'utilisateur authentifié (un identifiant inconnu ou étranger renvoie 404).
* Zone réservée aux administrateurs : ``/admin/users*``, ``/admin/documents*``,
  les routes de téléversement et les routes d'ingestion ``/documents*``.

Sécurité des téléversements
---------------------------

* Limite de taille ``MAX_UPLOAD_MB`` (50 Mo) appliquée pendant la lecture du
  téléversement et dans la contrainte de vérification de la base de données.
* Octets magiques PDF : ``%PDF-`` doit être présent dans les 1024 premiers
  octets.
* Déduplication SHA-256 et ``UNIQUE(sha256)``.
* Écriture atomique sur disque sous ``pdf/<sha256>.pdf`` (fichier temporaire +
  renommage).
* Les chemins stockés sont résolus et doivent rester dans ``pdf_dir`` (garde
  contre la traversée de répertoires dans ``resolve_stored_pdf`` /
  ``resolve_document_pdf``).

Injection de prompt et sécurité LLM
-----------------------------------

* Le prompt système du chat demande au modèle de répondre uniquement à partir
  des passages récupérés et traite le texte récupéré et l'historique comme des
  données non fiables.
* Pendant l'ingestion, l'extrait PDF envoyé au LLM de métadonnées est encadré
  par ``<document>...</document>`` avec une consigne explicite d'ignorer toute
  instruction qu'il contient.
* Jev ne renvoie que des décisions typées ; une mauvaise décision coûte une
  reformulation ou une requête moins bonne, pas un refus ni une action
  arbitraire.

Sécurité SQL
------------

* Toutes les valeurs sont des paramètres liés (``%s``) ; le SQL dynamique
  n'interpole que des fragments de colonnes fixes ou des clés autorisées.
* Les mises à jour de métadonnées filtrent les champs par liste blanche.

Disponibilité / fail-open
-------------------------

* Panne de Jev : valeurs par défaut du judge (``needs_context=true``,
  ``conversational=false``, ``metadata_query=false``), grade conserve tous les
  passages (ou citation 0).
* Échec du LLM de métadonnées : l'ingestion se poursuit avec les métadonnées
  existantes/vides.
* Échec de la reformulation : le message brut est utilisé, sans filtres.
