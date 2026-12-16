---
name: project_bug_ca_intranet_ifp_oct2026
description: "CA Intranet IFP : double-comptage Nevea trouvé et escaladé, email envoyé à Thomas/Éléonore, ticket ECT-507 Terminé(e) le 15/12 — suite dépend de la réponse de Nevea"
metadata:
  node_type: memory
  type: project
  originSessionId: 28cfa69f-5667-4d68-9a82-3160b58d84c4
  modified: 2026-12-15T13:00:22.327Z
---

**Statut (15/12/2026)** : **ECT-507 clos (Terminé(e))**, email envoyé à Thomas/Éléonore. En
attente de la réponse de Nevea — si elle arrive, ça rouvrira probablement un nouveau ticket ou
un commentaire sur celui-ci plutôt que de rester sur un statut "en cours". Plus rien à chercher
côté code/DB de ce dépôt sur ce sujet — confirmé à plusieurs reprises à des dates différentes
(JSON Nevea et `compilcerca.stats_agences` quasi parfaitement identiques, écart <1€ sur ~19M€).

## Ce qui est acquis

- **Cause** : le webservice Nevea renvoie, pour des mois déjà clos, des montants qui continuent
  de bouger plusieurs semaines après coup — pas un bug de synchro/mapping dans
  `production_nevea_sage.php` (qui recopie fidèlement ce que Nevea renvoie, lu intégralement).
- **Cholet octobre** (signalement initial de Thomas COEURET, agence à 0€ alors qu'il y avait de
  l'activité réelle) : résolu, stable depuis le 09/12.
- **Découverte du 15/12, plus grave que Cholet** : une même ligne de formation (famille "Titre
  Professionnel Transport routier") comptée à l'identique dans le relevé d'octobre ET celui de
  novembre à la fois — confirmé sur 2 agences indépendantes (BEQUET Auneau-Bleury-St-Symphorien,
  69 090,17€, code produit T311 ; Saint Georges les Baillargeaux, 26 799,50€, code T331) :
  95 889,67€ double-comptés, apparus le même jour (15/12) après être restés à 0€ toute la semaine
  précédente. Détail technique : `sources/Echanges_claude_code/ECT-507-anomalies-nevea-20261215.md`.
  Version courte pour Nevea : `...-synthese-20261215.md` + `.pdf` (attaché au ticket Jira,
  pièce jointe 62962, commentaire 79249).
- **Archivage quotidien** (déployé 07-10/12, détail dans `sources/applisWeb/nevea/CLAUDE.md`) :
  c'est lui qui a permis de prouver ce double-comptage — un fichier
  `sources/Echanges_claude_code/historique/<AAAA-MM-JJ>/<AAAA-MM>.json` par jour, capturé à
  08:05, en place depuis le 09/12.
- **Email envoyé (15/12)** à Thomas COEURET (DGD Formation Pro) et Éléonore MICHAUD (comptable),
  en réponse à leur signalement du 01/12 (`TR_ BUG INTRANET CA.eml`).
- Ce conteneur ne peut pas appeler l'API Nevea en direct (DNS résout, TCP/TLS time out) —
  impossible de retester la stabilité de l'API nous-mêmes au-delà des JSON déjà capturés.

**Why** : reporting visible direction (Thomas = DGD Formation Pro), chiffres contradictoires
présentés en réunion de dépense — sujet de crédibilité pour Informatique, pas juste technique.

**How to apply** : si ce ticket revient, la suite attendue est une réponse de Nevea, pas une
relecture de code — ne pas re-creuser `production_nevea_sage.php`/`Chiffre_affaire.sql.php`
(déjà fait, propre, cause écartée côté dépôt). Ne pas proposer de « geler » les mois passés : la
réconciliation continue (réimport live) est un choix voulu par Christophe, pas le bug. Vérifier
d'abord si Nevea a répondu (commentaires Jira ECT-507) avant de relancer une nouvelle analyse de
zéro.
