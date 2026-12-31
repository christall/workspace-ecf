---
name: project-ect588-validation-heures-zero
description: "ECT-588 — CLOS 31/12 : validation des heures qui retombe à 0 (tableau d'heures), déployé recette+prod, confirmé par Christophe"
metadata:
  node_type: memory
  type: project
  originSessionId: current
  modified: 2026-12-31T15:45:18.250Z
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

**CLOS 31/12/2026** : 2 commits construits en plumbing git (sans toucher le working tree en
cours), un par branche de base (`ect588-heures-validation-0-recette-php7.4` sur
`origin/recette-php7.4`, `ect588-heures-validation-0-recette-php8.5` sur
`origin/recette-php8.5` — `CLAUDE.md` inséré dans la version propre à chaque branche, pas celle,
plus courte, d'`ECT-447-php85` : un remplacement brut aurait reperdu de la doc comme lors de
l'incident ECT-447 déjà documenté). Commandes push données à Christophe ; confirmé par lui
« en recette, testé, et en prod ». Ticket transitionné **Terminé(e)** (commentaire de résolution
posté, commentId 80672) ; 4h imputées en Tempo (worklog 14807, 31/12 14:00, issueId 72726,
vérifié par relecture). **ECT-183 clos le 31/12 sur demande de Christophe** (commentaire
commentId 80673 précisant que le lien avec la cause réelle d'ECT-588 n'a jamais été confirmé
techniquement — fermé par décision de Christophe, pas par preuve que le souci de chemin
symlink décrit dans ECT-183 ait été reproduit ni corrigé).

**Why** : éviter de rejouer toute l'investigation (fausses pistes comprises) si une session
revient sur le sujet (ex. si ECT-183 est repris un jour).
**How to apply** : chantier clos, rien à reprendre sauf si régression signalée.
