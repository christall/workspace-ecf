---
name: project-ect588-validation-heures-zero
description: "ECT-588 — validation des heures qui retombe à 0 (tableau d'heures) : cause trouvée et corrigée en working tree PlanniFProWeb le 31/12"
metadata:
  node_type: memory
  type: project
  originSessionId: current
  modified: 2026-12-31T09:34:15.443Z
---

Ticket **ECT-588** (Bug, High, epic ECT-21 INTRANET, sprint 5929, assigné Christophe), créé
30/12 à partir d'un mail de Bénédicte Brunet (plusieurs responsables : heures validées qui
retombent à 0, contournement = tout refaire jour par jour dans le planning compilé).

**Cause trouvée et corrigée le 31/12/2026** (détail complet dans
`sources/PlanniFProWeb/CLAUDE.md` § « Validation des heures qui retombe à 0 ») :
- `saisie_heures.js` omettait d'envoyer au serveur toute ligne affichée à 0 (`if (vHeures!=0)`)
  — "0" et "non soumis" étaient indistinguables côté serveur.
- `plannings.sql.php` (`aSqlEnregistreHeuresArganClient` ET `aSqlEnregistreHeuresPlanniFPro`,
  même défaut dans les deux) remettait à `null` **puis forçait à 0** la colonne de validation
  (`sec_val`/`duree_val`) de **toutes** les lignes du jour/salarié, pas seulement celles de la
  soumission en cours — écrasant silencieusement des lignes déjà correctement saisies par le
  formateur (masquées par la priorité d'affichage val > sais > calc, données `sais` intactes
  mais invisibles).
- Correctif : JS envoie désormais toute ligne (y compris 0 explicite) ; SQL ne réinitialise/ne
  coerce plus que les lignes présentes dans `T_enreg_htrav_` (jointure), jamais tout le jour.
- **Fausses pistes explorées et écartées avant de trouver la vraie cause** : pas de `.env` en
  jeu ; le symlink mort `/MonAgence/` référencé par `applisWeb/gestion/serverside/arganClient/js/
  tableauDHeures.js` (capital DH) est une **copie morte non chargée** — le vrai fichier live est
  `applisWeb/gestion/html/js/tableaudheures.js` (minuscules), qui utilise déjà le mécanisme
  moderne `window.plgProUrl`/`INTRANET_PLANNIFPROWEB_URL`, sans rapport avec le bug réel.
- **ECT-183** (même epic, ouvert depuis 06/2026, To Do (Dev) Low, aucune description) reste non
  tranché : parle d'un souci de chemin sur un dossier symlinké "serverside", formulation
  différente d'ECT-588 — pas confirmé si même cause, pas creusé plus (hors scope une fois la
  vraie cause d'ECT-588 trouvée ailleurs).
- **Vérifié** : `plannings.sql.php` et `saisie_heures.js` sont identiques entre
  `origin/recette-php7.4` et `origin/recette-php8.5` (PlanniFProWeb) — le correctif s'applique
  quelle que soit la branche que Christophe pulle. `php -l`/`node --check` OK sur les 2 fichiers
  modifiés + le CLAUDE.md.

**État au 31/12** : correctif en **working tree uniquement** (PlanniFProWeb, branche locale
`ECT-447-php85`), **pas committé** (règle : commit sources/* sur demande explicite de
Christophe). Pas de test réel en recette/WAMP fait. Pas de commentaire posté sur ECT-588/ECT-183.

**Why** : éviter de rejouer toute l'investigation (fausses pistes comprises) si la session
reprend plus tard.
**How to apply** : reprendre avec « reprends ECT-588 ». Prochaine étape = test réel en recette
(saisie formateur ≥2 lignes un même jour, validation responsable, vérifier qu'aucune ne retombe
à 0), puis branche dédiée + MR si Christophe valide le correctif.
